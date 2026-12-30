import base64
import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Union
from cryptography.fernet import Fernet, InvalidToken
from jose import jwt
from passlib.context import CryptContext
from backend.core.config import settings

logger = logging.getLogger(__name__)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ALGORITHM = "HS256"
_ENC_PREFIX = "enc:v1:"


def _get_fernet() -> Fernet:
    key = base64.urlsafe_b64encode(
        hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    )
    return Fernet(key)


def encrypt_secret(value: str | None) -> str | None:
    """Encrypt a secret for storage at rest using Fernet (idempotent)."""
    if not value:
        return value
    if value.startswith(_ENC_PREFIX):
        return value
    token = _get_fernet().encrypt(value.encode("utf-8")).decode("utf-8")
    return f"{_ENC_PREFIX}{token}"


def decrypt_secret(value: str | None) -> str | None:
    """Decrypt a Fernet-encrypted secret; falls back to plaintext for legacy rows."""
    if not value:
        return value
    if not value.startswith(_ENC_PREFIX):
        return value
    raw = value[len(_ENC_PREFIX):]
    try:
        return _get_fernet().decrypt(raw.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        logger.warning("Could not decrypt stored secret — SECRET_KEY may have changed.")
        return None


def decrypt_repo_credentials(cfg: Any) -> tuple[str | None, str | None, str | None]:
    """Return (github_token, gemini_api_key, webhook_secret) decrypted from a RepositoryConfig."""
    if cfg is None:
        return None, None, None
    return (
        decrypt_secret(getattr(cfg, "github_token", None)),
        decrypt_secret(getattr(cfg, "gemini_api_key", None)),
        decrypt_secret(getattr(cfg, "webhook_secret", None)),
    )

def create_access_token(subject: Union[str, Any], expires_delta: timedelta = None) -> str:
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode = {"exp": expire, "sub": str(subject), "type": "access"}
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def create_refresh_token(subject: Union[str, Any], expires_delta: timedelta = None) -> str:
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(days=7)
    to_encode = {"exp": expire, "sub": str(subject), "type": "refresh"}
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)
