import secrets
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.dependencies import get_db
from backend.models.repo_config import RepositoryConfig
from backend.schemas.repo_config import RepoConfigCreate, RepoConfigCreated, RepoConfigRead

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


@router.post("/", response_model=RepoConfigCreated, status_code=201)
async def connect_repository(
    payload: RepoConfigCreate,
    db: AsyncSession = Depends(get_db),
):
    """Connect or update a GitHub repository with its own token, webhook secret, and optional Gemini key."""
    repo_name = payload.repository.strip()
    if "/" not in repo_name or len(repo_name.split("/")) != 2:
        raise HTTPException(status_code=400, detail="Repository must be in 'owner/repo' format.")

    result = await db.execute(
        select(RepositoryConfig).where(RepositoryConfig.repository == repo_name)
    )
    existing = result.scalars().first()
    secret = (payload.webhook_secret or "").strip() or (
        existing.webhook_secret if existing and existing.webhook_secret else secrets.token_hex(24)
    )
    gemini_key = payload.gemini_api_key.strip()
    if not gemini_key:
        raise HTTPException(status_code=400, detail="Your Gemini API key is required.")

    if existing:
        existing.default_branch = payload.default_branch.strip() or "main"
        existing.github_token = payload.github_token.strip()
        existing.webhook_secret = secret
        existing.gemini_api_key = gemini_key
        existing.is_active = True
        db.add(existing)
        await db.commit()
        await db.refresh(existing)
        cfg = existing
    else:
        cfg = RepositoryConfig(
            repository=repo_name,
            default_branch=payload.default_branch.strip() or "main",
            github_token=payload.github_token.strip(),
            webhook_secret=secret,
            gemini_api_key=gemini_key,
            is_active=True,
        )
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)

    base = _to_read(cfg)
    return RepoConfigCreated(**base.model_dump(), webhook_secret=cfg.webhook_secret)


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
