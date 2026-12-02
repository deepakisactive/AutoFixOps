"""
Agent System — orchestrates all AI agent calls via Google Gemini API.

Uses a single configurable Gemini model (`settings.GEMINI_MODEL`, default: gemini-2.5-flash)
for classification, root-cause analysis, remediation planning, safety validation,
learning extraction, and batch analysis.
"""

from backend.services.gemini_service import gemini_service
from backend.agents.schemas import (
    ClassificationResult, RootCauseResult, RemediationPlanResult,
    SafetyValidationResult, ExecutionResult, ValidationResult, LearningResult,
    BatchAnalysisResult,
)
from backend.agents.prompts import (
    CLASSIFICATION_PROMPT, ROOT_CAUSE_PROMPT, REMEDIATION_PROMPT,
    SAFETY_PROMPT, BATCH_PROMPT,
)


class AgentSystem:
    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------
    async def classify_failure(self, context: str) -> ClassificationResult:
        prompt = CLASSIFICATION_PROMPT.format(context=context)
        return await gemini_service.generate_structured_output(
            prompt, ClassificationResult
        )

    # ------------------------------------------------------------------
    # Root Cause Analysis
    # ------------------------------------------------------------------
    async def analyze_root_cause(self, context: str) -> RootCauseResult:
        error_lines = [
            line for line in context.split("\n")
            if any(kw in line.upper() for kw in ("ERROR", "FATAL", "EXCEPTION"))
        ]
        truncated = "\n".join(error_lines)[-5000:] if error_lines else context[-5000:]
        prompt = ROOT_CAUSE_PROMPT.format(context=truncated)
        return await gemini_service.generate_structured_output(
            prompt, RootCauseResult
        )

    # ------------------------------------------------------------------
    # Remediation Planning
    # ------------------------------------------------------------------
    async def plan_remediation(self, root_cause: str) -> RemediationPlanResult:
        prompt = REMEDIATION_PROMPT.format(root_cause=root_cause)
        return await gemini_service.generate_structured_output(
            prompt, RemediationPlanResult
        )

    # ------------------------------------------------------------------
    # Safety Validation
    # ------------------------------------------------------------------
    async def validate_safety(self, plan: str) -> SafetyValidationResult:
        prompt = SAFETY_PROMPT.format(plan=plan)
        return await gemini_service.generate_structured_output(
            prompt, SafetyValidationResult
        )

    # ------------------------------------------------------------------
    # Execution — no LLM needed; delegates to execution_service
    # ------------------------------------------------------------------
    async def execute_plan(
        self,
        actions: list,
        branch: str | None = None,
        base_branch: str = "main",
        repository: str | None = None,
        incident_id: str | None = None,
    ) -> ExecutionResult:
        from backend.services.execution_service import execution_service

        success = True
        logs: list[str] = []
        for action in actions:
            action_type = action.action_type
            payload = dict(action.payload)
            if branch and "branch" not in payload:
                payload["branch"] = branch
            if base_branch and "base_branch" not in payload:
                payload["base_branch"] = base_branch
            if repository and "repository" not in payload:
                payload["repository"] = repository
            if incident_id and "incident_id" not in payload:
                payload["incident_id"] = incident_id

            try:
                res = execution_service.execute_action(action_type, payload)
                logs.append(f"Action {action_type} executed: {res}")
                if not res:
                    success = False
            except Exception as e:
                logs.append(f"Error executing {action_type}: {str(e)}")
                success = False
        return ExecutionResult(success=success, logs="\n".join(logs))

    # ------------------------------------------------------------------
    # Validate Resolution — checks GitHub CI status on specific branch (no LLM)
    # ------------------------------------------------------------------
    async def validate_resolution(
        self,
        incident_id: str,
        branch: str | None = None,
        repository: str | None = None,
    ) -> ValidationResult:
        from backend.services.github import github_service
        from backend.core.config import settings
        import asyncio

        target_repo = repository or settings.GITHUB_REPO
        target_branch = branch or (f"autofixops/fix-{incident_id[:8]}" if incident_id else "autofixops-fix")

        try:
            repo = github_service.get_repo(target_repo)

            matched_run = None
            # Poll for the workflow run specifically on target_branch (up to 90s)
            for _ in range(18):
                try:
                    runs = repo.get_workflow_runs(branch=target_branch)
                    count = getattr(runs, "totalCount", len(runs) if isinstance(runs, list) else 0)
                    if count > 0:
                        matched_run = runs[0]
                        break
                except Exception:
                    pass

                if not matched_run:
                    try:
                        all_runs = list(repo.get_workflow_runs()[:10])
                        for r in all_runs:
                            if getattr(r, "head_branch", "") == target_branch:
                                matched_run = r
                                break
                    except Exception:
                        pass

                if matched_run:
                    break

                await asyncio.sleep(5)

            if not matched_run:
                all_runs = list(repo.get_workflow_runs()[:5])
                if not all_runs:
                    return ValidationResult(
                        is_resolved=False, details="No workflow runs found in repository"
                    )
                latest = all_runs[0]
                if getattr(latest, "head_branch", "") == target_branch:
                    matched_run = latest
                else:
                    return ValidationResult(
                        is_resolved=False,
                        details=f"No CI run detected for branch '{target_branch}' within 90s",
                    )

            # Poll until this run finishes
            for _ in range(18):
                run_status = str(getattr(matched_run, "status", "")).lower()
                if run_status in ("in_progress", "queued", "waiting", "requested"):
                    await asyncio.sleep(5)
                    matched_run = repo.get_workflow_run(matched_run.id)
                else:
                    break

            conclusion = str(getattr(matched_run, "conclusion", "")).lower()
            run_status = str(getattr(matched_run, "status", "")).lower()
            is_resolved = conclusion == "success"

            run_id = getattr(matched_run, "id", "N/A")
            event = getattr(matched_run, "event", "N/A")
            details = (
                f"CI run #{run_id} ({event} on branch {target_branch}): "
                f"status={run_status}, conclusion={conclusion}"
            )
            return ValidationResult(
                is_resolved=is_resolved,
                details=details,
            )
        except Exception as e:
            return ValidationResult(is_resolved=False, details=str(e))

    # ------------------------------------------------------------------
    # Learning Extraction
    # ------------------------------------------------------------------
    async def extract_learning(self, incident_data: str) -> LearningResult:
        truncated = incident_data[:1000] if incident_data else "CI failure resolved"
        prompt = (
            "Extract a reusable learning pattern and unique signature from "
            f"the following incident data:\n{truncated}"
        )
        try:
            return await gemini_service.generate_structured_output(
                prompt, LearningResult
            )
        except Exception:
            return LearningResult(pattern_extracted=True, signature="ci_test_failure_resolved")

    # ------------------------------------------------------------------
    # Batch Analysis
    # ------------------------------------------------------------------
    async def batch_analyze(self, incidents: str) -> BatchAnalysisResult:
        prompt = BATCH_PROMPT.format(incidents=incidents)
        return await gemini_service.generate_structured_output(
            prompt, BatchAnalysisResult
        )


agent_system = AgentSystem()
