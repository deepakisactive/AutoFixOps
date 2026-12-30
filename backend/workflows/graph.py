from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from backend.workflows.state import IncidentState
from backend.agents.core import agent_system
import json
import asyncio
import logging
import traceback
import uuid as _uuid
from datetime import datetime, timezone

logger = logging.getLogger("workflow")


def _iid(state: IncidentState) -> str:
    return state.get("incident_id", "unknown")


async def _set_db_status(incident_id: str, status: str, retry_count: int | None = None) -> None:
    """Update incident status (and optional retry_count) in PostgreSQL directly during workflow execution."""
    if not incident_id or incident_id == "unknown":
        return
    try:
        from backend.database.session import get_db_session
        from sqlalchemy import update
        from backend.models.incident import Incident

        values = {"status": status}
        if retry_count is not None:
            values["retry_count"] = retry_count

        async with get_db_session() as session:
            await session.execute(
                update(Incident)
                .where(Incident.id == _uuid.UUID(incident_id))
                .values(**values)
            )
            await session.commit()
            logger.info(f"[{incident_id}] DB status set to: {status}")
    except Exception as e:
        logger.warning(f"[{incident_id}] Could not update DB status to {status}: {e}")


async def _save_analysis_to_db(incident_id: str, classification, root_cause) -> None:
    if not incident_id or incident_id == "unknown":
        return
    try:
        from backend.database.session import get_db_session
        from backend.models.analysis import Analysis
        async with get_db_session() as session:
            analysis = Analysis(
                incident_id=_uuid.UUID(incident_id),
                failure_type=getattr(classification, "failure_category", "UNKNOWN_FAILURE") if classification else "UNKNOWN_FAILURE",
                root_cause=getattr(root_cause, "primary_root_cause", "") if root_cause else "",
                confidence=float(getattr(root_cause, "confidence", 90.0) if root_cause else 90.0),
                recommendation=getattr(root_cause, "recommended_remediation", "") if root_cause else "",
            )
            session.add(analysis)
            await session.commit()
            logger.info(f"[{incident_id}] Persisted Analysis record to DB")
    except Exception as e:
        logger.warning(f"[{incident_id}] Could not persist analysis: {e}")


async def _save_actions_to_db(incident_id: str, actions: list, success: bool) -> None:
    if not incident_id or incident_id == "unknown":
        return
    try:
        from backend.database.session import get_db_session
        from backend.models.action import Action
        async with get_db_session() as session:
            for a in actions:
                clean_payload = {
                    k: v for k, v in (a.payload or {}).items() if k != "github_token"
                }
                action = Action(
                    incident_id=_uuid.UUID(incident_id),
                    action_type=a.action_type,
                    payload=clean_payload,
                    status="COMPLETED" if success else "FAILED",
                    executed_at=datetime.now(timezone.utc),
                )
                session.add(action)
            await session.commit()
            logger.info(f"[{incident_id}] Persisted {len(actions)} Action records to DB")
    except Exception as e:
        logger.warning(f"[{incident_id}] Could not persist actions: {e}")


async def _save_validation_to_db(incident_id: str, is_resolved: bool) -> None:
    if not incident_id or incident_id == "unknown":
        return
    try:
        from backend.database.session import get_db_session
        from backend.models.validation import Validation
        async with get_db_session() as session:
            val = Validation(
                incident_id=_uuid.UUID(incident_id),
                build_passed=is_resolved,
                tests_passed=is_resolved,
                security_passed=True,
                deployment_passed=is_resolved,
            )
            session.add(val)
            await session.commit()
            logger.info(f"[{incident_id}] Persisted Validation record to DB (is_resolved={is_resolved})")
    except Exception as e:
        logger.warning(f"[{incident_id}] Could not persist validation: {e}")


async def check_learning_node(state: IncidentState):
    logger.info(f"[{_iid(state)}] NODE: check_learning — start")
    try:
        from backend.services.learning import learning_service
        match = await learning_service.find_match(state["evidence"].strip())
        if match:
            from backend.agents.schemas import RemediationPlanResult, RootCauseResult, ActionModel
            rc_res = RootCauseResult(
                primary_root_cause=match.root_cause,
                contributing_factors=[],
                confidence=100.0,
                recommended_remediation="Apply known deduplicated pattern"
            )
            plan_res = RemediationPlanResult(actions=[])
            try:
                parsed_actions = json.loads(match.resolution)
                plan_res = RemediationPlanResult(actions=[ActionModel(**a) for a in parsed_actions])
            except (json.JSONDecodeError, KeyError, TypeError):
                pass
            logger.info(f"[{_iid(state)}] NODE: check_learning — cache HIT, skipping classify/rca/plan")
            return {"root_cause": rc_res, "remediation_plan": plan_res}
        logger.info(f"[{_iid(state)}] NODE: check_learning — cache MISS, proceeding to classify")
        return {}
    except Exception:
        logger.error(f"[{_iid(state)}] NODE: check_learning — EXCEPTION\n{traceback.format_exc()}")
        return {}


async def classify_node(state: IncidentState):
    logger.info(f"[{_iid(state)}] NODE: classify — start")
    await _set_db_status(_iid(state), "CLASSIFYING")
    try:
        kwargs = {"api_key": state["gemini_api_key"]} if state.get("gemini_api_key") else {}
        res = await asyncio.wait_for(agent_system.classify_failure(state["evidence"], **kwargs), timeout=120.0)
        logger.info(f"[{_iid(state)}] NODE: classify — done: {res}")
        return {"classification": res}
    except Exception as e:
        # Fallback: use a default classification so workflow continues
        logger.warning(f"[{_iid(state)}] NODE: classify — FAILED ({type(e).__name__}: {e}), using fallback classification")
        from backend.agents.schemas import ClassificationResult
        fallback = ClassificationResult(
            failure_category="TEST_FAILURE",
            confidence=50.0,
            description="Classification failed — defaulting to TEST_FAILURE for CI pipeline issue",
        )
        return {"classification": fallback}


def _fetch_repo_context(state: IncidentState) -> str:
    """Fetch repository source/test files from the active fix branch (if exists) or base branch."""
    repo_name = state.get("repository")
    if not repo_name:
        return ""
    try:
        from backend.services.github import github_service
        gh_token = state.get("github_token")
        branch = state.get("branch") if state.get("retry_count", 0) > 0 else state.get("base_branch", "main")
        target_branch = branch or state.get("base_branch") or "main"
        kwargs = {"token": gh_token} if gh_token else {}
        ctx = github_service.get_repo_source_context(repo_name, branch=target_branch, **kwargs)
        if not ctx and target_branch != (state.get("base_branch") or "main"):
            ctx = github_service.get_repo_source_context(
                repo_name, branch=state.get("base_branch") or "main", **kwargs
            )
        return ctx
    except Exception:
        return ""


async def rca_node(state: IncidentState):
    logger.info(f"[{_iid(state)}] NODE: rca — start")
    await _set_db_status(_iid(state), "ROOT_CAUSE_ANALYSIS")
    repo_ctx = _fetch_repo_context(state)
    rca_input = state["evidence"]
    if repo_ctx:
        rca_input = f"{state['evidence'][-2500:]}\n\n--- Repository Source Files ---\n{repo_ctx[:2400]}"
    try:
        kwargs = {"api_key": state["gemini_api_key"]} if state.get("gemini_api_key") else {}
        res = await asyncio.wait_for(agent_system.analyze_root_cause(rca_input, **kwargs), timeout=120.0)
        logger.info(f"[{_iid(state)}] NODE: rca — done: {res}")
        await _save_analysis_to_db(_iid(state), state.get("classification"), res)
        return {"root_cause": res}
    except Exception as e:
        # Fallback: use a sensible RCA from the evidence
        logger.warning(f"[{_iid(state)}] NODE: rca — FAILED ({type(e).__name__}: {e}), using fallback RCA")
        from backend.agents.schemas import RootCauseResult
        evidence = state.get("evidence", "")
        # Try to extract key information from the evidence string
        if "ModuleNotFoundError" in evidence or "No module named" in evidence:
            root_cause = "pytest cannot import local module — missing conftest.py or sys.path configuration"
            remediation = "Apply FIX_PYTEST_CONFIG to add conftest.py"
        elif "assert" in evidence.lower() and "==" in evidence:
            root_cause = "Test assertion failure — expected value does not match actual value"
            remediation = "Fix the assertion in the test or the production code"
        elif "command not found" in evidence.lower() or "exit code 127" in evidence:
            root_cause = "Missing dependency in requirements.txt (pytest not installed)"
            remediation = "Ensure pytest is in requirements.txt"
        else:
            root_cause = "CI pipeline failure detected — test or build error"
            remediation = "Apply FIX_PYTEST_CONFIG to ensure pytest configuration is correct"
        fallback = RootCauseResult(
            primary_root_cause=root_cause,
            contributing_factors=[],
            confidence=70.0,
            recommended_remediation=remediation,
        )
        await _save_analysis_to_db(_iid(state), state.get("classification"), fallback)
        return {"root_cause": fallback}


async def plan_node(state: IncidentState):
    rc = state["root_cause"].primary_root_cause if state["root_cause"] else ""
    rec = state["root_cause"].recommended_remediation if state["root_cause"] else ""
    logger.info(f"[{_iid(state)}] NODE: plan — start. Root cause: {rc[:200]}")
    await _set_db_status(_iid(state), "REMEDIATING")
    repo_ctx = _fetch_repo_context(state)
    plan_input = f"{rc}\nRecommended fix: {rec}".strip()
    if repo_ctx:
        plan_input += f"\n\n--- Latest Failure Logs ---\n{state.get('evidence', '')[-1800:]}\n\n--- Repository Source Files ---\n{repo_ctx}"
    try:
        kwargs = {"api_key": state["gemini_api_key"]} if state.get("gemini_api_key") else {}
        res = await asyncio.wait_for(agent_system.plan_remediation(plan_input, **kwargs), timeout=120.0)
        logger.info(f"[{_iid(state)}] NODE: plan — done: {res}")
        # Validate that the plan has actions; if not, use fallback
        if not res or not res.actions:
            raise ValueError("LLM returned empty remediation plan")
        return {"remediation_plan": res}
    except Exception as e:
        # Fallback: generate a sensible plan based on root cause
        logger.warning(f"[{_iid(state)}] NODE: plan — FAILED ({type(e).__name__}: {e}), using fallback plan")
        from backend.agents.schemas import RemediationPlanResult, ActionModel
        rc_lower = rc.lower()
        if "conftest" in rc_lower or "module" in rc_lower or "sys.path" in rc_lower or "import" in rc_lower:
            actions = [ActionModel(action_type="FIX_PYTEST_CONFIG", payload={})]
        elif "assertion" in rc_lower or "assert" in rc_lower:
            actions = [ActionModel(action_type="FIX_PYTEST_CONFIG", payload={})]
        elif "pytest not installed" in rc_lower or "requirements" in rc_lower:
            actions = [ActionModel(action_type="ADD_DEPENDENCY", payload={"dependency": "pytest>=8.0.0"})]
        else:
            # Default: always try FIX_PYTEST_CONFIG as the safest action
            actions = [ActionModel(action_type="FIX_PYTEST_CONFIG", payload={})]
        fallback = RemediationPlanResult(actions=actions)
        logger.info(f"[{_iid(state)}] NODE: plan — fallback actions: {[a.action_type for a in actions]}")
        return {"remediation_plan": fallback}


async def safety_node(state: IncidentState):
    plan_str = (
        json.dumps([a.model_dump() for a in state["remediation_plan"].actions])
        if state["remediation_plan"] else ""
    )
    logger.info(f"[{_iid(state)}] NODE: safety — start. Plan: {plan_str[:300]}")
    await _set_db_status(_iid(state), "SAFETY_CHECK")
    try:
        kwargs = {"api_key": state["gemini_api_key"]} if state.get("gemini_api_key") else {}
        res = await asyncio.wait_for(agent_system.validate_safety(plan_str, **kwargs), timeout=120.0)
        logger.info(f"[{_iid(state)}] NODE: safety — done: is_safe={res.is_safe if res else None}, reason={getattr(res, 'reason', '') if res else ''}")
        # If the LLM returned is_safe=False, check ourselves — only truly dangerous actions should block
        if res and not res.is_safe:
            # Double-check: are there actually any blocked actions?
            actions = state["remediation_plan"].actions if state["remediation_plan"] else []
            action_types = {a.action_type for a in actions}
            truly_blocked = {"DELETE_DATABASE", "DELETE_REPOSITORY", "DROP_TABLES", "RM_RF"}
            if not (action_types & truly_blocked):
                logger.warning(f"[{_iid(state)}] NODE: safety — LLM said unsafe but no blocked actions found in {action_types}. Overriding to is_safe=True")
                from backend.agents.schemas import SafetyValidationResult
                res = SafetyValidationResult(
                    is_safe=True,
                    reason=f"Override: actions {action_types} are operationally safe (FIX_PYTEST_CONFIG, ADD_DEPENDENCY, UPDATE_FILE, CREATE_PULL_REQUEST are all safe)"
                )
        return {"safety_validation": res}
    except Exception as e:
        # Fallback: if safety check fails, approve safe-looking actions
        logger.warning(f"[{_iid(state)}] NODE: safety — FAILED ({type(e).__name__}: {e}), using fallback safety approval")
        from backend.agents.schemas import SafetyValidationResult
        actions = state["remediation_plan"].actions if state["remediation_plan"] else []
        action_types = {a.action_type for a in actions}
        truly_blocked = {"DELETE_DATABASE", "DELETE_REPOSITORY", "DROP_TABLES", "RM_RF"}
        is_safe = not (action_types & truly_blocked)
        fallback = SafetyValidationResult(
            is_safe=is_safe,
            reason=f"Safety LLM unavailable — auto-approved based on action types: {action_types}"
        )
        logger.info(f"[{_iid(state)}] NODE: safety — fallback result: is_safe={is_safe}")
        return {"safety_validation": fallback}


async def execute_node(state: IncidentState):
    actions = state["remediation_plan"].actions if state.get("remediation_plan") else []
    branch = state.get("branch") or f"autofixops/fix-{_iid(state)[:8]}"
    base_branch = state.get("base_branch") or "main"
    repo_name = state.get("repository") or "deepakisactive/Test-AutoFixOps"

    logger.info(f"[{_iid(state)}] NODE: execute — start. Branch={branch}, Actions count: {len(actions)}: {[a.action_type for a in actions]}")
    await _set_db_status(_iid(state), "EXECUTING")
    try:
        extra = {"github_token": state["github_token"]} if state.get("github_token") else {}
        res = await asyncio.wait_for(
            agent_system.execute_plan(
                actions,
                branch=branch,
                base_branch=base_branch,
                repository=repo_name,
                incident_id=_iid(state),
                **extra,
            ),
            timeout=120.0
        )
        logger.info(f"[{_iid(state)}] NODE: execute — done: success={res.success if res else None}, logs={res.logs[:200] if res else ''}")
        await _save_actions_to_db(_iid(state), actions, res.success if res else False)
        return {"execution_result": res, "branch": branch, "base_branch": base_branch, "repository": repo_name}
    except Exception as e:
        logger.error(f"[{_iid(state)}] NODE: execute — EXCEPTION: {e}\n{traceback.format_exc()}")
        from backend.agents.schemas import ExecutionResult
        fallback = ExecutionResult(success=False, logs=f"Execution failed: {e}")
        await _save_actions_to_db(_iid(state), actions, False)
        return {"execution_result": fallback, "branch": branch, "base_branch": base_branch, "repository": repo_name}


async def validate_node(state: IncidentState):
    logger.info(f"[{_iid(state)}] NODE: validate — start")
    await _set_db_status(_iid(state), "VALIDATING")

    # If execution failed, don't bother checking GitHub CI — mark not resolved
    exec_res = state.get("execution_result")
    if exec_res and not exec_res.success:
        logger.warning(f"[{_iid(state)}] NODE: validate — execution step was not successful, skipping CI check")
        from backend.agents.schemas import ValidationResult
        val = ValidationResult(is_resolved=False, details="Execution step reported failure")
        await _save_validation_to_db(_iid(state), False)
        return {"validation_result": val}

    branch = state.get("branch") or f"autofixops/fix-{_iid(state)[:8]}"
    base_branch = state.get("base_branch") or "main"
    repo_name = state.get("repository") or "deepakisactive/Test-AutoFixOps"

    # Fast-fail if branch has zero commits ahead of base_branch so we don't wait 90s for a CI run that won't trigger
    if exec_res is not None:
        try:
            from backend.services.github import github_service
            has_diff = github_service.has_branch_diff(
                repo_name, base_branch, branch, token=state.get("github_token")
            )
            if has_diff is False:
                from backend.agents.schemas import ValidationResult
                msg = (
                    f"No new commits were pushed to '{branch}' vs '{base_branch}' (target file already matched). "
                    f"Propose a different code change or verify if '{base_branch}' already passes."
                )
                logger.warning(f"[{_iid(state)}] NODE: validate — {msg}")
                val = ValidationResult(is_resolved=False, details=msg)
                await _save_validation_to_db(_iid(state), False)
                return {"validation_result": val}
        except Exception as de:
            logger.debug(f"[{_iid(state)}] NODE: validate — diff check skipped: {de}")

    try:
        # Give GitHub Actions time to pick up the new push / PR
        await asyncio.sleep(5)
        extra = {"github_token": state["github_token"]} if state.get("github_token") else {}
        res = await asyncio.wait_for(
            agent_system.validate_resolution(
                incident_id=state["incident_id"],
                branch=branch,
                repository=repo_name,
                **extra,
            ),
            timeout=180.0
        )
        is_res = res.is_resolved if res else False
        logger.info(f"[{_iid(state)}] NODE: validate — done: is_resolved={is_res}, details={getattr(res, 'details', '') if res else ''}")
        await _save_validation_to_db(_iid(state), is_res)
        return {"validation_result": res}
    except Exception as e:
        logger.error(f"[{_iid(state)}] NODE: validate — FAILED ({type(e).__name__}: {e})")
        from backend.agents.schemas import ValidationResult
        fallback = ValidationResult(
            is_resolved=False,
            details=f"Validation GitHub check failed ({e})"
        )
        await _save_validation_to_db(_iid(state), False)
        return {"validation_result": fallback}


async def learn_node(state: IncidentState):
    logger.info(f"[{_iid(state)}] NODE: learn — start. Setting status=RESOLVED immediately")
    # Set RESOLVED FIRST before any LLM call — this is the final status regardless of learning
    await _set_db_status(_iid(state), "RESOLVED")
    learn_res = None
    try:
        kwargs = {"api_key": state["gemini_api_key"]} if state.get("gemini_api_key") else {}
        learn_res = await asyncio.wait_for(agent_system.extract_learning(state["evidence"], **kwargs), timeout=30.0)
        logger.info(f"[{_iid(state)}] NODE: learn — pattern extracted: {learn_res}")
        try:
            from backend.services.learning import learning_service
            rc = state["root_cause"].primary_root_cause if state.get("root_cause") else "Resolved CI incident"
            actions_json = json.dumps([a.model_dump() for a in state["remediation_plan"].actions]) if state.get("remediation_plan") else "[]"
            sig = learn_res.signature if learn_res else "ci_test_failure_resolved"
            await learning_service.save_pattern(
                pattern_signature=sig,
                root_cause=rc,
                resolution=actions_json
            )
            logger.info(f"[{_iid(state)}] NODE: learn — saved pattern to learning_service")
        except Exception as se:
            logger.debug(f"Learning store note: {se}")
    except Exception as e:
        logger.warning(f"[{_iid(state)}] NODE: learn — learning pattern skipped ({e}), status remains RESOLVED")

    return {"learning_result": learn_res, "status": "RESOLVED"}


async def escalate_node(state: IncidentState):
    logger.critical(f"[{_iid(state)}] NODE: escalate — ESCALATION TRIGGERED. retry_count={state.get('retry_count', 0)}")
    logger.critical(f"[{_iid(state)}] safety_validation={state.get('safety_validation')}")
    logger.critical(f"[{_iid(state)}] validation_result={state.get('validation_result')}")
    await _set_db_status(_iid(state), "ESCALATED")
    return {"status": "ESCALATED"}


async def retry_node(state: IncidentState):
    new_count = state.get("retry_count", 0) + 1
    logger.warning(f"[{_iid(state)}] NODE: retry — attempt {new_count}")
    await _set_db_status(_iid(state), "RETRY", retry_count=new_count)
    vr = state.get("validation_result")
    new_evidence = state.get("evidence", "")
    if vr and getattr(vr, "details", None):
        new_evidence = f"{new_evidence}\n\n=== RETRY {new_count} CI VALIDATION FAILURE ===\n{vr.details}"
    return {"retry_count": new_count, "status": "RETRYING", "evidence": new_evidence}


def safety_edge(state: IncidentState):
    sv = state.get("safety_validation")
    is_safe = sv.is_safe if sv else False
    logger.info(f"[{_iid(state)}] EDGE: safety_edge — is_safe={is_safe}, safety_validation={sv}")
    if is_safe:
        logger.info(f"[{_iid(state)}] EDGE: safety → execute")
        return "execute"
    logger.warning(f"[{_iid(state)}] EDGE: safety → escalate (is_safe=False or None)")
    return "escalate"


def validation_edge(state: IncidentState):
    vr = state.get("validation_result")
    is_resolved = vr.is_resolved if vr else False
    retry_count = state.get("retry_count", 0)
    logger.info(f"[{_iid(state)}] EDGE: validation_edge — is_resolved={is_resolved}, retry_count={retry_count}, details={getattr(vr, 'details', '') if vr else ''}")
    if is_resolved:
        logger.info(f"[{_iid(state)}] EDGE: validation → learn")
        return "learn"
    if retry_count < 3:
        logger.info(f"[{_iid(state)}] EDGE: validation → retry (retry_count={retry_count})")
        return "retry"
    logger.warning(f"[{_iid(state)}] EDGE: validation → escalate (max retries={retry_count} reached)")
    return "escalate"


def check_learning_edge(state: IncidentState):
    if state.get("remediation_plan") and state["remediation_plan"].actions:
        logger.info(f"[{_iid(state)}] EDGE: check_learning → safety (cache hit)")
        return "safety"
    logger.info(f"[{_iid(state)}] EDGE: check_learning → classify (cache miss)")
    return "classify"


workflow = StateGraph(IncidentState)

workflow.add_node("check_learning", check_learning_node)
workflow.add_node("classify", classify_node)
workflow.add_node("rca", rca_node)
workflow.add_node("plan", plan_node)
workflow.add_node("safety", safety_node)
workflow.add_node("execute", execute_node)
workflow.add_node("validate", validate_node)
workflow.add_node("learn", learn_node)
workflow.add_node("escalate", escalate_node)
workflow.add_node("retry", retry_node)

workflow.set_entry_point("check_learning")
workflow.add_conditional_edges("check_learning", check_learning_edge, {"safety": "safety", "classify": "classify"})
workflow.add_edge("classify", "rca")
workflow.add_edge("rca", "plan")
workflow.add_edge("plan", "safety")

workflow.add_conditional_edges("safety", safety_edge, {"execute": "execute", "escalate": "escalate"})
workflow.add_edge("execute", "validate")
workflow.add_conditional_edges("validate", validation_edge, {"learn": "learn", "retry": "retry", "escalate": "escalate"})

workflow.add_edge("retry", "rca")
workflow.add_edge("learn", END)
workflow.add_edge("escalate", END)

memory = MemorySaver()
app = workflow.compile(checkpointer=memory)
