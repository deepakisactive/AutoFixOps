from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.dependencies import get_db, get_current_active_user, RoleChecker
from backend.core.config import settings
from backend.schemas.incident import IncidentCreate, IncidentRead, IncidentUpdate
from backend.models.incident import Incident
from backend.models.evidence import Evidence
from backend.models.analysis import Analysis
from backend.models.action import Action
from backend.models.validation import Validation
from backend.database.repository import BaseRepository
from backend.models.user import User
from backend.services.github import github_service
from backend.services.incident_service import (
    collect_evidence,
    create_and_dispatch_incident,
)
import backend.workers.worker as worker_module
import uuid
import logging

logger = logging.getLogger(__name__)

router = APIRouter()
incident_repo = BaseRepository[Incident, IncidentCreate, IncidentUpdate](Incident)
allow_write = RoleChecker(["ADMIN", "ENGINEER", "AGENT"])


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


@router.post("/", response_model=IncidentRead, status_code=201)
async def create_incident(
    incident_in: IncidentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(allow_write),
):
    incident, _ = await create_and_dispatch_incident(
        db=db,
        repository=incident_in.repository,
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
    return await incident_repo.get_all(db, skip=skip, limit=limit)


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
    """Return full incident metadata along with persisted AI analyses, actions, and CI validations."""
    incident = await incident_repo.get(db, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    analyses_res = await db.execute(select(Analysis).where(Analysis.incident_id == incident_id))
    actions_res = await db.execute(select(Action).where(Action.incident_id == incident_id))
    vals_res = await db.execute(select(Validation).where(Validation.incident_id == incident_id))

    return {
        "incident": IncidentRead.model_validate(incident),
        "fix_branch": f"autofixops/fix-{str(incident.id)[:8]}",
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
        "actions": [
            {
                "id": str(act.id),
                "action_type": act.action_type,
                "payload": act.payload,
                "status": act.status,
                "executed_at": act.executed_at.isoformat() if act.executed_at else None,
            }
            for act in actions_res.scalars().all()
        ],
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
    evidence = collect_evidence(
        incident.repository, incident.branch, incident.pipeline_id, incident.severity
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
