from pydantic import BaseModel, Field
import uuid
from datetime import datetime


class RepoConfigCreate(BaseModel):
    repository: str = Field(..., description="GitHub repository in owner/repo format")
    default_branch: str = Field("main", description="Default target branch")
    github_token: str = Field(..., min_length=1, description="GitHub PAT with repo & workflow scope")
    gemini_api_key: str = Field(..., min_length=1, description="Your Google Gemini API key")
    webhook_secret: str | None = Field(None, description="Optional webhook secret (auto-generated if omitted)")
    verify_credentials: bool = Field(False, description="Validate GitHub access and Gemini API key before saving")


class RepoConfigRead(BaseModel):
    id: uuid.UUID
    repository: str
    default_branch: str
    is_active: bool
    has_github_token: bool
    has_webhook_secret: bool
    has_gemini_api_key: bool
    created_at: datetime
    updated_at: datetime


class RepoConfigCreated(RepoConfigRead):
    webhook_secret: str | None = None
