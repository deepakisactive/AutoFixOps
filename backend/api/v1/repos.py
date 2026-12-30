import secrets
import uuid
import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.dependencies import get_db
from backend.core.security import decrypt_secret, encrypt_secret
from backend.models.repo_config import RepositoryConfig
from backend.schemas.repo_config import RepoConfigCreate, RepoConfigCreated, RepoConfigRead
from backend.services.github import github_service

router = APIRouter()


def _to_read(cfg: RepositoryConfig) -> RepoConfigRead:
    return RepoConfigRead(
        id=cfg.id,
        repository=cfg.repository,
        default_branch=cfg.default_branch,
        is_active=cfg.is_active,
        has_github_token=bool(cfg.github_token),
        has_webhook_secret=bool(cfg.webhook_secret),
        has_gemini_api_key=bool(cfg.gemini_api_key),
        created_at=cfg.created_at,
        updated_at=cfg.updated_at,
    )


def _verify_repo_credentials(
    repo_name: str, branch: str, github_token: str, gemini_api_key: str
) -> dict:
    """Validate GitHub repo/branch/push permissions and Gemini API key before saving."""
    if "/" not in repo_name or len(repo_name.split("/")) != 2:
        raise HTTPException(status_code=400, detail="Repository must be in 'owner/repo' format.")

    try:
        repo = github_service.get_repo(repo_name, token=github_token)
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"GitHub could not access '{repo_name}' with the provided token: {e}",
        )

    try:
        repo.get_branch(branch)
    except Exception:
        raise HTTPException(
            status_code=400,
            detail=f"Branch '{branch}' was not found in '{repo_name}'.",
        )

    perms = getattr(repo, "permissions", None)
    if perms is not None and not getattr(perms, "push", False):
        raise HTTPException(
            status_code=400,
            detail=f"GitHub token lacks write/push access to '{repo_name}' (enable Contents: Read & Write).",
        )

    try:
        r = httpx.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            params={"key": gemini_api_key},
            timeout=10,
        )
        if r.status_code != 200:
            raise HTTPException(status_code=400, detail="Invalid Google Gemini API key.")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not verify Gemini API key: {e}")

    return {
        "ok": True,
        "repository": repo_name,
        "branch": branch,
        "push_access": True,
        "gemini_valid": True,
    }


@router.post("/verify")
async def verify_repository_credentials(payload: RepoConfigCreate):
    """Test GitHub token permissions and Gemini API key without persisting anything."""
    repo_name = payload.repository.strip()
    branch = payload.default_branch.strip() or "main"
    return _verify_repo_credentials(
        repo_name=repo_name,
        branch=branch,
        github_token=payload.github_token.strip(),
        gemini_api_key=payload.gemini_api_key.strip(),
    )


@router.post("/", response_model=RepoConfigCreated, status_code=201)
async def connect_repository(
    payload: RepoConfigCreate,
    db: AsyncSession = Depends(get_db),
):
    """Connect or update a GitHub repository with its own encrypted credentials."""
    repo_name = payload.repository.strip()
    if "/" not in repo_name or len(repo_name.split("/")) != 2:
        raise HTTPException(status_code=400, detail="Repository must be in 'owner/repo' format.")

    branch = payload.default_branch.strip() or "main"
    github_token = payload.github_token.strip()
    gemini_key = payload.gemini_api_key.strip()
    if not gemini_key:
        raise HTTPException(status_code=400, detail="Your Gemini API key is required.")

    if payload.verify_credentials:
        _verify_repo_credentials(
            repo_name=repo_name,
            branch=branch,
            github_token=github_token,
            gemini_api_key=gemini_key,
        )

    result = await db.execute(
        select(RepositoryConfig).where(RepositoryConfig.repository == repo_name)
    )
    existing = result.scalars().first()
    existing_secret = decrypt_secret(existing.webhook_secret) if existing and existing.webhook_secret else None
    plain_secret = (payload.webhook_secret or "").strip() or (
        existing_secret if existing_secret else secrets.token_hex(24)
    )

    if existing:
        existing.default_branch = branch
        existing.github_token = encrypt_secret(github_token) or github_token
        existing.webhook_secret = encrypt_secret(plain_secret)
        existing.gemini_api_key = encrypt_secret(gemini_key)
        existing.is_active = True
        db.add(existing)
        await db.commit()
        await db.refresh(existing)
        cfg = existing
    else:
        cfg = RepositoryConfig(
            repository=repo_name,
            default_branch=branch,
            github_token=encrypt_secret(github_token) or github_token,
            webhook_secret=encrypt_secret(plain_secret),
            gemini_api_key=encrypt_secret(gemini_key),
            is_active=True,
        )
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)

    base = _to_read(cfg)
    return RepoConfigCreated(**base.model_dump(), webhook_secret=plain_secret)


@router.get("/", response_model=list[RepoConfigRead])
async def list_repositories(db: AsyncSession = Depends(get_db)):
    """List all connected repositories (credentials are never returned)."""
    result = await db.execute(select(RepositoryConfig).order_by(RepositoryConfig.created_at.desc()))
    return [_to_read(cfg) for cfg in result.scalars().all()]


@router.delete("/{repo_id}", status_code=204)
async def disconnect_repository(repo_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Remove a connected repository configuration."""
    result = await db.execute(select(RepositoryConfig).where(RepositoryConfig.id == repo_id))
    cfg = result.scalars().first()
    if not cfg:
        raise HTTPException(status_code=404, detail="Repository configuration not found")
    await db.delete(cfg)
    await db.commit()
