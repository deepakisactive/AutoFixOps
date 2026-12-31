from datetime import datetime, timezone
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.dependencies import get_db, get_current_active_user, RoleChecker
from backend.core.config import settings
from backend.core.security import decrypt_repo_credentials
from backend.schemas.incident import IncidentCreate, IncidentRead, IncidentUpdate
from backend.models.incident import Incident
from backend.models.evidence import Evidence
from backend.models.analysis import Analysis
from backend.models.action import Action
from backend.models.validation import Validation
from backend.models.learning_pattern import LearningPattern
from backend.database.repository import BaseRepository
from backend.models.user import User
from backend.services.execution_service import execution_service
from backend.services.github import github_service
from backend.services.incident_service import (
    collect_evidence,
    create_and_dispatch_incident,
    get_repo_config,
)
import backend.workers.worker as worker_module
import uuid
import logging

logger = logging.getLogger(__name__)

router = APIRouter()
incident_repo = BaseRepository[Incident, IncidentCreate, IncidentUpdate](Incident)
allow_write = RoleChecker(["ADMIN", "ENGINEER", "AGENT"])


def _calc_duration_seconds(inc: Incident) -> int:
    created = inc.created_at
    if not created:
        return 0
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    if inc.status in ("RESOLVED", "ESCALATED") and inc.updated_at:
        end = inc.updated_at
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
    else:
        end = datetime.now(timezone.utc)
    return max(1, int((end - created).total_seconds()))


class GuardrailCheckRequest(BaseModel):
    action_type: str = "UPDATE_FILE"
    file_path: str = "app/main.py"
    content: str = ""


@router.post("/guardrails/check")
async def check_guardrails(payload: GuardrailCheckRequest):
    """Interactive zero-key sandbox endpoint running the real policy & AST safety validator."""
    return execution_service.validate_action_policy(
        action_type=payload.action_type,
        file_path=payload.file_path,
        content=payload.content,
    )


def _derive_pattern_signature(root_cause: str, failure_type: str, action_type: str) -> str:
    low = (root_cause or "").lower()
    if "conftest" in low or "sys.path" in low or "modulenotfounderror" in low:
        return "missing_conftest_py"
    if "syntaxerror" in low or "parenthesis" in low:
        return "syntax_error_main_py"
    if "calculate_discount" in low or "calculate_total" in low or "is_valid_quantity" in low or "assert" in low:
        return "logic_bug_main_py"
    if "dependency" in low or "requirements.txt" in low or "no module named" in low:
        return "missing_dependency"
    ft = (failure_type or "ci_failure").lower().replace(" ", "_")
    at = (action_type or "update_file").lower().replace(" ", "_")
    return f"{ft}_{at}"[:120]


async def _backfill_learning_patterns(db: AsyncSession) -> list[LearningPattern]:
    """Derive learned patterns from existing RESOLVED incidents if the table is empty."""
    inc_res = await db.execute(
        select(Incident)
        .where(Incident.is_deleted == False, Incident.status == "RESOLVED")
        .order_by(Incident.created_at.asc())
    )
    resolved_incs = list(inc_res.scalars().all())
    if not resolved_incs:
        return []

    inc_ids = [i.id for i in resolved_incs]
    a_res = await db.execute(
        select(Analysis).where(Analysis.incident_id.in_(inc_ids)).order_by(Analysis.created_at.asc())
    )
    latest_analysis: dict[uuid.UUID, Analysis] = {}
    for a in a_res.scalars().all():
        latest_analysis[a.incident_id] = a

    act_res = await db.execute(
        select(Action).where(Action.incident_id.in_(inc_ids)).order_by(Action.created_at.asc())
    )
    latest_action: dict[uuid.UUID, Action] = {}
    for act in act_res.scalars().all():
        latest_action[act.incident_id] = act

    grouped: dict[str, dict] = {}
    for inc in resolved_incs:
        a = latest_analysis.get(inc.id)
        act = latest_action.get(inc.id)
        rc = a.root_cause if a and a.root_cause else "Resolved CI pipeline failure"
        ft = a.failure_type if a and a.failure_type else "TEST_FAILURE"
        at = act.action_type if act and act.action_type else "UPDATE_FILE"
        sig = _derive_pattern_signature(rc, ft, at)
        if sig in grouped:
            grouped[sig]["occurrences"] += 1
            grouped[sig]["root_cause"] = rc
        else:
            grouped[sig] = {
                "root_cause": rc,
                "resolution": at,
                "occurrences": 1,
            }

    created: list[LearningPattern] = []
    for sig, meta in grouped.items():
        pat = LearningPattern(
            failure_signature=sig,
            root_cause=meta["root_cause"],
            resolution=meta["resolution"],
            success_rate=100.0,
            occurrences=meta["occurrences"],
        )
        db.add(pat)
        created.append(pat)

    await db.commit()
    for p in created:
        await db.refresh(p)
    created.sort(key=lambda x: x.occurrences, reverse=True)
    return created


@router.get("/learning/patterns")
async def list_learning_patterns(
    limit: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Return learned failure patterns persisted in PostgreSQL (auto-backfills from resolved runs once)."""
    result = await db.execute(
        select(LearningPattern)
        .order_by(LearningPattern.occurrences.desc(), LearningPattern.updated_at.desc())
        .limit(limit)
    )
    rows = list(result.scalars().all())
    if not rows:
        rows = await _backfill_learning_patterns(db)
        rows = rows[:limit]
    return {
        "count": len(rows),
        "patterns": [
            {
                "id": str(p.id),
                "failure_signature": p.failure_signature,
                "root_cause": p.root_cause,
                "resolution": p.resolution,
                "success_rate": p.success_rate,
                "occurrences": p.occurrences,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in rows
        ],
    }


@router.get("/github/runs")
async def list_failed_github_runs(
    repository: str | None = Query(None, description="owner/repo (defaults to GITHUB_REPO)"),
    branch: str | None = Query(None, description="Optional branch filter"),
    limit: int = Query(10, ge=1, le=30),
):
    """Fetch recent failed GitHub Actions workflow runs so users never have to type Run IDs manually."""
    target_repo = (repository or settings.GITHUB_REPO or "").strip()
    if not target_repo:
        raise HTTPException(status_code=400, detail="No repository provided or configured in GITHUB_REPO")
    try:
        runs = github_service.get_failed_workflow_runs(
            target_repo, branch=branch or None, limit=limit
        )
        return {"repository": target_repo, "branch": branch, "runs": runs}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.warning("Failed to list GitHub workflow runs for %s: %s", target_repo, e)
        raise HTTPException(status_code=502, detail=f"GitHub API error: {e}")


@router.get("/analytics/summary")
async def get_analytics_summary(
    repository: str | None = Query(None, description="Optional owner/repo filter"),
    db: AsyncSession = Depends(get_db),
):
    """Return aggregate KPI metrics, MTTR, failure category counts, and recent run durations."""
    query = select(Incident).where(Incident.is_deleted == False)
    if repository:
        query = query.where(Incident.repository == repository.strip())
    query = query.order_by(Incident.created_at.desc())
    inc_res = await db.execute(query)
    incidents = list(inc_res.scalars().all())

    total = len(incidents)
    resolved_incs = [i for i in incidents if i.status == "RESOLVED"]
    escalated_incs = [i for i in incidents if i.status == "ESCALATED"]
    resolved = len(resolved_incs)
    escalated = len(escalated_incs)
    active = total - resolved - escalated
    resolution_rate = int((resolved / total) * 100) if total > 0 else 0

    resolved_durations = [_calc_duration_seconds(i) for i in resolved_incs if i.created_at and i.updated_at]
    avg_resolution_seconds = (
        int(sum(resolved_durations) / len(resolved_durations)) if resolved_durations else None
    )

    failure_categories: dict[str, int] = {}
    latest_cat: dict[uuid.UUID, str] = {}
    latest_rc: dict[uuid.UUID, str] = {}
    latest_pr: dict[uuid.UUID, str] = {}
    if incidents:
        inc_ids = [i.id for i in incidents]
        a_res = await db.execute(
            select(Analysis)
            .where(Analysis.incident_id.in_(inc_ids))
            .order_by(Analysis.created_at.asc())
        )
        for a in a_res.scalars().all():
            latest_cat[a.incident_id] = a.failure_type or "UNKNOWN_FAILURE"
            if a.root_cause:
                latest_rc[a.incident_id] = a.root_cause
        for cat in latest_cat.values():
            failure_categories[cat] = failure_categories.get(cat, 0) + 1

        act_res = await db.execute(
            select(Action)
            .where(Action.incident_id.in_(inc_ids))
            .order_by(Action.created_at.asc())
        )
        for act in act_res.scalars().all():
            p = act.payload or {}
            if isinstance(p.get("pr_url"), str) and p["pr_url"].startswith("http"):
                latest_pr[act.incident_id] = p["pr_url"]

    repo_cfg_cache: dict[str, str | None] = {}
    recent_runs = []
    for i in incidents[:15]:
        pr_url = latest_pr.get(i.id)
        if not pr_url and i.status == "RESOLVED":
            if i.repository not in repo_cfg_cache:
                cfg = await get_repo_config(db, i.repository)
                gh_tok, _, _ = decrypt_repo_credentials(cfg)
                repo_cfg_cache[i.repository] = gh_tok
            found_url, _ = github_service.get_pr_info_and_diffs(
                i.repository,
                head_branch=f"autofixops/fix-{str(i.id)[:8]}",
                token=repo_cfg_cache[i.repository],
            )
            if found_url:
                pr_url = found_url
        recent_runs.append(
            {
                "id": str(i.id),
                "pipeline_id": i.pipeline_id,
                "branch": i.branch,
                "status": i.status,
                "duration_seconds": _calc_duration_seconds(i),
                "created_at": i.created_at.isoformat() if i.created_at else None,
                "root_cause": (latest_rc.get(i.id) or "")[:160],
                "failure_type": latest_cat.get(i.id),
                "pr_url": pr_url,
            }
        )

    return {
        "total": total,
        "active": active,
        "resolved": resolved,
        "escalated": escalated,
        "resolution_rate": resolution_rate,
        "avg_resolution_seconds": avg_resolution_seconds,
        "failure_categories": failure_categories,
        "recent_runs": recent_runs,
    }


@router.post("/", response_model=IncidentRead, status_code=201)
async def create_incident(
    incident_in: IncidentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(allow_write),
):
    repo_name = incident_in.repository.strip()
    if settings.GITHUB_REPO and repo_name != settings.GITHUB_REPO:
        repo_cfg = await get_repo_config(db, repo_name)
        gh_token, gemini_key, _ = decrypt_repo_credentials(repo_cfg)
        if not repo_cfg or not gh_token or not gemini_key:
            raise HTTPException(
                status_code=400,
                detail="External repositories must be connected first with their own GitHub Token and Gemini API Key.",
            )

    incident, _ = await create_and_dispatch_incident(
        db=db,
        repository=repo_name,
        branch=incident_in.branch,
        pipeline_id=incident_in.pipeline_id,
        severity=incident_in.severity,
        status=incident_in.status,
        retry_count=incident_in.retry_count,
        source="github",
        deduplicate=False,
    )
    return incident


@router.get("/", response_model=list[IncidentRead])
async def list_incidents(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(Incident)
        .where(Incident.is_deleted == False)
        .order_by(Incident.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(result.scalars().all())


@router.get("/{incident_id}", response_model=IncidentRead)
async def get_incident(
    incident_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    incident = await incident_repo.get(db, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


@router.get("/{incident_id}/details")
async def get_incident_details(
    incident_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Return full incident metadata, AI analyses, sanitized actions, CI validations, PR link, and logs."""
    incident = await incident_repo.get(db, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    analyses_res = await db.execute(
        select(Analysis).where(Analysis.incident_id == incident_id).order_by(Analysis.created_at.asc())
    )
    actions_res = await db.execute(
        select(Action).where(Action.incident_id == incident_id).order_by(Action.created_at.asc())
    )
    vals_res = await db.execute(
        select(Validation).where(Validation.incident_id == incident_id).order_by(Validation.created_at.asc())
    )
    ev_res = await db.execute(
        select(Evidence).where(Evidence.incident_id == incident_id).order_by(Evidence.created_at.asc())
    )

    actions_list = list(actions_res.scalars().all())
    serialized_actions = []
    diffs: list[dict] = []
    pr_url = None
    for act in actions_list:
        clean_payload = {
            k: v for k, v in (act.payload or {}).items() if k != "github_token"
        }
        if isinstance(clean_payload.get("pr_url"), str) and clean_payload["pr_url"].startswith("http"):
            pr_url = clean_payload["pr_url"]
        if isinstance(clean_payload.get("diff"), str) and clean_payload["diff"].strip():
            diffs.append({
                "filename": clean_payload.get("file_path") or clean_payload.get("path") or "patch",
                "patch": clean_payload["diff"],
            })
        serialized_actions.append(
            {
                "id": str(act.id),
                "action_type": act.action_type,
                "payload": clean_payload,
                "status": act.status,
                "executed_at": act.executed_at.isoformat() if act.executed_at else None,
            }
        )

    fix_branch = f"autofixops/fix-{str(incident.id)[:8]}"
    if not diffs or not pr_url:
        repo_cfg = await get_repo_config(db, incident.repository)
        gh_token, _, _ = decrypt_repo_credentials(repo_cfg)
        fetched_url, fetched_diffs = github_service.get_pr_info_and_diffs(
            incident.repository,
            pr_url=pr_url,
            head_branch=fix_branch,
            token=gh_token,
        )
        if not pr_url and fetched_url:
            pr_url = fetched_url
        if not diffs and fetched_diffs:
            diffs = fetched_diffs

    ev_chunks = []
    for ev in ev_res.scalars().all():
        if isinstance(ev.data, dict) and ev.data.get("text"):
            ev_chunks.append(str(ev.data["text"]))
    evidence_logs = "\n\n".join(ev_chunks)[-6000:] if ev_chunks else ""

    return {
        "incident": IncidentRead.model_validate(incident),
        "fix_branch": fix_branch,
        "pr_url": pr_url,
        "diffs": diffs,
        "duration_seconds": _calc_duration_seconds(incident),
        "evidence_logs": evidence_logs,
        "analyses": [
            {
                "id": str(a.id),
                "failure_type": a.failure_type,
                "root_cause": a.root_cause,
                "confidence": a.confidence,
                "recommendation": a.recommendation,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in analyses_res.scalars().all()
        ],
        "actions": serialized_actions,
        "validations": [
            {
                "id": str(v.id),
                "build_passed": v.build_passed,
                "tests_passed": v.tests_passed,
                "security_passed": v.security_passed,
                "deployment_passed": v.deployment_passed,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in vals_res.scalars().all()
        ],
    }


@router.post("/{incident_id}/retry", response_model=IncidentRead)
async def retry_incident(
    incident_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(allow_write),
):
    incident = await incident_repo.get(db, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    incident = await incident_repo.update(
        db, db_obj=incident,
        obj_in={"status": "RETRY", "retry_count": incident.retry_count + 1},
    )
    repo_cfg = await get_repo_config(db, incident.repository)
    gh_token, _, _ = decrypt_repo_credentials(repo_cfg)
    evidence = collect_evidence(
        incident.repository,
        incident.branch,
        incident.pipeline_id,
        incident.severity,
        github_token=gh_token,
    )
    try:
        ev_record = Evidence(
            incident_id=incident.id,
            source="github",
            data={"text": evidence},
        )
        db.add(ev_record)
        await db.commit()
    except Exception as e:
        logger.warning(f"Could not persist evidence record: {e}")

    task = worker_module.process_incident.delay(incident_id=str(incident.id), evidence=evidence)
    logger.info(f"Dispatched retry process_incident task {getattr(task, 'id', 'mocked')} for incident {incident.id}")
    return incident


@router.post("/{incident_id}/escalate", response_model=IncidentRead)
async def escalate_incident(
    incident_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(allow_write),
):
    incident = await incident_repo.get(db, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    incident = await incident_repo.update(db, db_obj=incident, obj_in={"status": "ESCALATED"})
    return incident
