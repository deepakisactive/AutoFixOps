"""
Shared incident creation, GitHub evidence collection, deduplication, and dispatch helpers.
Supports per-repository GitHub tokens from RepositoryConfig as well as global defaults.
"""

import logging
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.security import decrypt_repo_credentials
from backend.models.evidence import Evidence
from backend.models.incident import Incident
from backend.models.repo_config import RepositoryConfig
from backend.services.github import github_service
import backend.workers.worker as worker_module

logger = logging.getLogger(__name__)


async def get_repo_config(db: AsyncSession, repository: str) -> RepositoryConfig | None:
    """Return active RepositoryConfig for a given owner/repo, if registered."""
    if not repository or not isinstance(repository, str):
        return None
    result = await db.execute(
        select(RepositoryConfig).where(
            RepositoryConfig.repository == repository,
            RepositoryConfig.is_active == True,
        )
    )
    return result.scalars().first()


def resolve_pipeline_id(
    repository: str,
    branch: str,
    pipeline_id: str | None,
    github_token: str | None = None,
) -> str:
    """
    Use the caller-supplied pipeline_id if explicit; otherwise auto-detect
    the latest failed GitHub Actions run for the repository/branch.
    """
    cleaned = (pipeline_id or "").strip()
    if cleaned and cleaned.lower() != "auto":
        return cleaned

    if repository:
        try:
            kwargs = {"token": github_token} if github_token else {}
            latest = github_service.get_latest_failed_run(repository, branch=branch, **kwargs)
            if latest and latest.get("id"):
                return str(latest["id"])
        except Exception as e:
            logger.debug("Could not auto-detect pipeline_id from GitHub: %s", e)

    return f"auto-{uuid.uuid4().hex[:8]}"


def collect_evidence(
    repository: str,
    branch: str,
    pipeline_id: str,
    severity: str,
    extra_context: str = "",
    github_token: str | None = None,
) -> str:
    """Gather failure context and CI logs from GitHub Actions."""
    evidence = (
        f"Incident for repository={repository} branch={branch} "
        f"pipeline={pipeline_id} severity={severity}\n"
    )
    if extra_context:
        evidence += f"{extra_context.rstrip()}\n"

    try:
        kwargs = {"token": github_token} if github_token else {}
        if pipeline_id and pipeline_id.isdigit():
            logs = github_service.get_workflow_logs(repository, int(pipeline_id), **kwargs)
            if logs:
                evidence += f"\n--- Pipeline Logs (Run #{pipeline_id}) ---\n{logs}"
        elif repository:
            latest = github_service.get_latest_failed_run(repository, branch=branch, **kwargs)
            if latest and latest.get("id"):
                run_id = int(latest["id"])
                logs = github_service.get_workflow_logs(repository, run_id, **kwargs)
                if logs:
                    evidence += f"\n--- GitHub Actions Failure Logs (Run #{run_id}) ---\n{logs}"
    except Exception as e:
        logger.debug("Could not retrieve extra GitHub logs: %s", e)

    return evidence


async def find_existing_incident(
    db: AsyncSession, repository: str, pipeline_id: str
) -> Incident | None:
    """Return an active/existing non-deleted incident matching repository + pipeline_id."""
    result = await db.execute(
        select(Incident).where(
            Incident.repository == repository,
            Incident.pipeline_id == pipeline_id,
            Incident.is_deleted == False,
        )
    )
    return result.scalars().first()


async def create_and_dispatch_incident(
    db: AsyncSession,
    repository: str,
    branch: str = "main",
    pipeline_id: str | None = None,
    severity: str = "high",
    status: str = "OPEN",
    retry_count: int = 0,
    source: str = "github",
    extra_context: str = "",
    deduplicate: bool = False,
) -> tuple[Incident, bool]:
    """
    Create an Incident in PostgreSQL, collect & persist GitHub CI logs, and
    enqueue the Celery remediation workflow.
    """
    repo_cfg = await get_repo_config(db, repository)
    gh_token, _, _ = decrypt_repo_credentials(repo_cfg)

    resolved_pipeline_id = resolve_pipeline_id(
        repository, branch, pipeline_id, github_token=gh_token
    )

    if deduplicate and resolved_pipeline_id:
        existing = await find_existing_incident(db, repository, resolved_pipeline_id)
        if existing:
            return existing, False

    incident = Incident(
        repository=repository,
        branch=branch,
        pipeline_id=resolved_pipeline_id,
        severity=severity,
        status=status,
        retry_count=retry_count,
    )
    db.add(incident)
    await db.commit()
    await db.refresh(incident)

    evidence = collect_evidence(
        repository=incident.repository,
        branch=incident.branch,
        pipeline_id=incident.pipeline_id,
        severity=incident.severity,
        extra_context=extra_context,
        github_token=gh_token,
    )
    try:
        ev_record = Evidence(
            incident_id=incident.id,
            source=source,
            data={"text": evidence},
        )
        db.add(ev_record)
        await db.commit()
    except Exception as e:
        logger.warning("Could not persist evidence record: %s", e)

    task = worker_module.process_incident.delay(
        incident_id=str(incident.id), evidence=evidence
    )
    task_id = getattr(task, "id", "mocked")
    logger.info("Dispatched process_incident task %s for incident %s", task_id, incident.id)
    return incident, True
