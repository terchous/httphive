import hashlib
import os
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

api_key_header = APIKeyHeader(name="x-api-key", auto_error=False)

_engine = None
_SessionLocal = None


def get_db():
    global _engine, _SessionLocal
    if _engine is None:
        from sqlalchemy import create_engine
        from httphive_backend.database import get_database_url
        _engine = create_engine(get_database_url())
        from httphive_backend.database import Base
        Base.metadata.create_all(bind=_engine)
    if _SessionLocal is None:
        from sqlalchemy.orm import sessionmaker
        _SessionLocal = sessionmaker(bind=_engine)
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_api_key_from_env() -> str | None:
    """Get API key from environment variable (12 factor app principle).
    
    The API key should be stored in the environment, not in config files.
    Primary source: API_KEY env var
    """
    return os.environ.get("API_KEY")


def hash_api_key(key: str) -> str:
    """Hash an API key for secure storage using SHA-256."""
    return hashlib.sha256(key.encode()).hexdigest()


def verify_api_key(api_key: str, db: Session = Depends(get_db)) -> bool:
    """Verify the API key against environment or database.
    
    Priority:
    1. API_KEY env var (12 factor - primary)
    2. Database-stored keys (for multi-key support)
    """
    if not api_key:
        return False
    
    env_key = get_api_key_from_env()
    if env_key and api_key == env_key:
        return True
    
    from httphive_backend.database import ApiKey
    key_hash = hash_api_key(api_key)
    stored_key = db.query(ApiKey).filter(ApiKey.key_hash == key_hash).first()
    if stored_key:
        if stored_key.is_active:
            return True
        return False
    
    return False


async def get_api_key(
    api_key: str = Depends(api_key_header),
    db: Session = Depends(get_db),
):
    """Dependency to require and validate API key."""
    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required. Provide x-api-key header.",
        )
    
    if not verify_api_key(api_key, db):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key.",
        )
    
    return api_key