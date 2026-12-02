from fastapi import APIRouter, Depends, HTTPException, Request, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.dependencies import get_db
from backend.core.config import settings
from backend.services.github import github_service
from backend.services.incident_service import (
    create_and_dispatch_incident,
    find_existing_incident,
)
import hmac
import hashlib
import json
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


def verify_github_signature(payload_body: bytes, signature: str | None, secret: str | None) -> bool:
    """Verify GitHub webhook signature using HMAC-SHA256."""
    if not secret:
        logger.warning("GITHUB_WEBHOOK_SECRET not configured, skipping signature verification")
        return True
    if not signature:
        return False
    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"), payload_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/github", status_code=202)
async def github_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_hub_signature_256: str | None = Header(None),
    x_github_event: str | None = Header(None),
):
    """
    Receive GitHub Actions webhooks, persist an Incident + CI logs in PostgreSQL,
    and dispatch autonomous remediation automatically.
    """
    body = await request.body()

    if not verify_github_signature(body, x_hub_signature_256, settings.GITHUB_WEBHOOK_SECRET):
        raise HTTPException(status_code=403, detail="Invalid webhook signature")

    try:
        payload = json.loads(body.decode("utf-8")) if body else {}
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    if x_github_event == "ping":
        return {"status": "ok", "message": "pong", "zen": payload.get("zen", "")}

    workflow_run = payload.get("workflow_run") or {}
    action = payload.get("action")
    conclusion = (workflow_run.get("conclusion") or "").lower()

    if action == "completed" and conclusion == "failure":
        repo_name = (
            (workflow_run.get("repository") or {}).get("full_name")
            or (payload.get("repository") or {}).get("full_name")
            or settings.GITHUB_REPO
            or "unknown/repo"
        )
        branch = workflow_run.get("head_branch") or "main"

        # Prevent recursive incidents triggered by AutoFixOps' own fix branches
        if branch.startswith("autofixops/"):
            logger.info("Ignoring failure on AutoFixOps branch %s", branch)
            return {
                "status": "ignored",
                "message": f"Ignoring failure on remediation branch '{branch}'.",
            }

        run_id = str(workflow_run.get("id") or "") or None
        extra_context = (
            f"Triggered by GitHub Webhook (event={x_github_event or 'workflow_run'}, "
            f"workflow={workflow_run.get('name', 'CI')}, "
            f"url={workflow_run.get('html_url', '')})"
        )

        incident, created_new = await create_and_dispatch_incident(
            db=db,
            repository=repo_name,
            branch=branch,
            pipeline_id=run_id,
            severity="high",
            status="OPEN",
            source="github_webhook",
            extra_context=extra_context,
            deduplicate=bool(run_id),
        )

        if not created_new:
            logger.info("Duplicate webhook ignored for %s run %s (incident %s)", repo_name, run_id, incident.id)
            return {
                "status": "duplicate",
                "message": "Incident already exists for this workflow run.",
                "incident_id": str(incident.id),
                "repository": incident.repository,
                "branch": incident.branch,
                "pipeline_id": incident.pipeline_id,
            }

        logger.info("Incident created from webhook: %s (%s #%s)", incident.id, repo_name, incident.pipeline_id)
        return {
            "status": "accepted",
            "message": "Failure event received, incident created and queued.",
            "incident_id": str(incident.id),
            "repository": incident.repository,
            "branch": incident.branch,
            "pipeline_id": incident.pipeline_id,
        }

    return {"status": "ignored", "message": "Event not related to failure."}


@router.post("/github/sync", status_code=202)
async def sync_latest_failed_run(
    db: AsyncSession = Depends(get_db),
    repository: str | None = Query(None, description="owner/repo (defaults to GITHUB_REPO)"),
    branch: str | None = Query(None, description="Optional branch filter"),
):
    """
    Auto-detect the latest failed GitHub Actions workflow run for the repository
    (ignoring autofixops/* branches) and trigger an incident without manual Run ID input.
    """
    target_repo = (repository or settings.GITHUB_REPO or "").strip()
    if not target_repo:
        raise HTTPException(status_code=400, detail="No repository provided or configured in GITHUB_REPO")

    try:
        failed_runs = github_service.get_failed_workflow_runs(
            target_repo, branch=branch or None, limit=5
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {e}")

    if not failed_runs:
        return {
            "status": "no_failures",
            "message": f"No failed workflow runs found for {target_repo}" + (f" ({branch})" if branch else ""),
        }

    # Find the most recent failed run that isn't already tracked
    for run in failed_runs:
        run_id = str(run["id"])
        existing = await find_existing_incident(db, target_repo, run_id)
        if existing:
            continue

        incident, _ = await create_and_dispatch_incident(
            db=db,
            repository=target_repo,
            branch=run.get("head_branch") or branch or "main",
            pipeline_id=run_id,
            severity="high",
            status="OPEN",
            source="github_sync",
            extra_context=f"Auto-synced failed GitHub Actions run '{run.get('name', 'CI')}' ({run.get('html_url', '')})",
            deduplicate=False,
        )
        return {
            "status": "accepted",
            "message": f"Auto-detected failed run #{run_id} and queued remediation.",
            "incident_id": str(incident.id),
            "repository": incident.repository,
            "branch": incident.branch,
            "pipeline_id": incident.pipeline_id,
        }

    latest = failed_runs[0]
    existing = await find_existing_incident(db, target_repo, str(latest["id"]))
    return {
        "status": "already_tracked",
        "message": f"Latest failed run #{latest['id']} is already tracked.",
        "incident_id": str(existing.id) if existing else None,
        "pipeline_id": str(latest["id"]),
    }
