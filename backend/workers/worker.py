from celery import Celery
from backend.core.config import settings
import asyncio
import logging
import traceback
import uuid as _uuid
from backend.workflows.graph import app as workflow_app

logger = logging.getLogger(__name__)

celery_app = Celery(
    "worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND
)

# NOTE: No task_routes — tasks go to the default 'celery' queue which the
# worker already listens on. Routing to 'main-queue' while the worker
# listens on 'celery' means tasks are never received.


async def _update_incident_status(incident_id: str, status: str) -> None:
    """Update incident status in PostgreSQL using get_db_session."""
    try:
        from backend.database.session import get_db_session
        from sqlalchemy import update
        from backend.models.incident import Incident

        async with get_db_session() as session:
            await session.execute(
                update(Incident)
                .where(Incident.id == _uuid.UUID(incident_id))
                .values(status=status)
            )
            await session.commit()
            logger.info(f"[{incident_id}] DB status updated to: {status}")
    except Exception:
        logger.exception(f"[{incident_id}] Failed to update DB status to {status}")


async def _get_incident_meta(incident_id: str) -> tuple[str, str]:
    """Fetch repository and target base branch for the incident."""
    try:
        from backend.database.session import get_db_session
        from sqlalchemy import select
        from backend.models.incident import Incident

        async with get_db_session() as session:
            result = await session.execute(
                select(Incident).where(Incident.id == _uuid.UUID(incident_id))
            )
            inc = result.scalars().first()
            if inc:
                return inc.repository, inc.branch
    except Exception:
        pass
    return settings.GITHUB_REPO, "main"


@celery_app.task(name="backend.workers.worker.process_incident", bind=True)
def process_incident(self, incident_id: str, evidence: str):
    logger.info(f"[TASK RECEIVED] incident_id={incident_id}")
    logger.info(f"[{incident_id}] Evidence (first 200 chars): {evidence[:200]}")

    # Mark incident as INVESTIGATING in DB
    asyncio.run(_update_incident_status(incident_id, "INVESTIGATING"))

    repo_name, base_branch = asyncio.run(_get_incident_meta(incident_id))
    fix_branch = f"autofixops/fix-{incident_id[:8]}"

    initial_state = {
        "incident_id": incident_id,
        "evidence": evidence,
        "classification": None,
        "root_cause": None,
        "remediation_plan": None,
        "safety_validation": None,
        "execution_result": None,
        "validation_result": None,
        "learning_result": None,
        "retry_count": 0,
        "status": "INVESTIGATING",
        "branch": fix_branch,
        "base_branch": base_branch,
        "repository": repo_name,
        "last_commit_sha": None,
    }

    try:
        logger.info(f"[{incident_id}] Invoking LangGraph workflow …")
        final_state = asyncio.run(
            workflow_app.ainvoke(
                initial_state,
                config={"configurable": {"thread_id": incident_id}},
            )
        )
        final_status = final_state.get("status", "RESOLVED")
        logger.info(f"[{incident_id}] Workflow completed. Final status: {final_status}")
    except Exception as exc:
        final_status = "ESCALATED"
        logger.error(f"[{incident_id}] Workflow raised an exception: {exc}")
        logger.error(traceback.format_exc())

    # Write final status back to DB
    asyncio.run(_update_incident_status(incident_id, final_status))
    logger.info(f"[{incident_id}] process_incident task done. Returned: {final_status}")
    return final_status

