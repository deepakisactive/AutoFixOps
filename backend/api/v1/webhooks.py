from fastapi import APIRouter, Depends, HTTPException, Request, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.dependencies import get_db
from backend.core.config import settings
from backend.core.security import decrypt_repo_credentials
from backend.services.github import github_service
from backend.services.incident_service import (
    create_and_dispatch_incident,
    find_existing_incident,
    get_repo_config,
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
        logger.warning("No webhook secret configured for this repo, skipping signature verification")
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
    Receive GitHub Actions webhooks for any connected repository, verify signature
    against the repository's configured webhook secret (or global fallback),
    persist Incident + CI logs, and dispatch autonomous remediation.
    """
    body = await request.body()
    try:
        payload = json.loads(body.decode("utf-8")) if body else {}
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    workflow_run = payload.get("workflow_run") or {}
    repo_name = (
        (workflow_run.get("repository") or {}).get("full_name")
        or (payload.get("repository") or {}).get("full_name")
        or settings.GITHUB_REPO
        or ""
    )

    repo_cfg = await get_repo_config(db, repo_name) if repo_name else None
    _, _, cfg_secret = decrypt_repo_credentials(repo_cfg)
    effective_secret = cfg_secret if cfg_secret else settings.GITHUB_WEBHOOK_SECRET

    if not verify_github_signature(body, x_hub_signature_256, effective_secret):
        raise HTTPException(status_code=403, detail="Invalid webhook signature")

    if x_github_event == "ping":
        return {"status": "ok", "message": "pong", "zen": payload.get("zen", "")}

    action = payload.get("action")
    conclusion = (workflow_run.get("conclusion") or "").lower()

    if action == "completed" and conclusion == "failure":
        target_repo = repo_name or "unknown/repo"
        branch = workflow_run.get("head_branch") or "main"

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
            repository=target_repo,
            branch=branch,
            pipeline_id=run_id,
            severity="high",
            status="OPEN",
            source="github_webhook",
            extra_context=extra_context,
            deduplicate=bool(run_id),
        )

        if not created_new:
            logger.info("Duplicate webhook ignored for %s run %s (incident %s)", target_repo, run_id, incident.id)
            return {
                "status": "duplicate",
                "message": "Incident already exists for this workflow run.",
                "incident_id": str(incident.id),
                "repository": incident.repository,
                "branch": incident.branch,
                "pipeline_id": incident.pipeline_id,
            }

        logger.info("Incident created from webhook: %s (%s #%s)", incident.id, target_repo, incident.pipeline_id)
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
    Auto-detect the latest failed GitHub Actions workflow run for any connected
    or configured repository and trigger remediation without manual Run ID input.
    """
    target_repo = (repository or settings.GITHUB_REPO or "").strip()
    if not target_repo:
        raise HTTPException(status_code=400, detail="No repository provided or configured")

    repo_cfg = await get_repo_config(db, target_repo)
    gh_token, gemini_key, _ = decrypt_repo_credentials(repo_cfg)
    if settings.GITHUB_REPO and target_repo != settings.GITHUB_REPO:
        if not repo_cfg or not gh_token or not gemini_key:
            raise HTTPException(
                status_code=400,
                detail="Public repositories must be connected first with their own GitHub Token and Gemini API Key.",
            )

    try:
        kwargs = {"token": gh_token} if gh_token else {}
        failed_runs = github_service.get_failed_workflow_runs(
            target_repo, branch=branch or None, limit=5, **kwargs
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
