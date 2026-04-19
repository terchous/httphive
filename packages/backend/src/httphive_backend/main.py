import os

from fastapi import FastAPI

from .routers.entries import router as entries_router

app = FastAPI(title="httphive", description="Backend API for httphive")

app.include_router(entries_router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def root():
    return {
        "name": "httphive",
        "version": "0.1.0",
        "database": get_db_info(),
    }


def get_db_info():
    """Get database connection info (without credentials)."""
    url = os.environ.get("DATABASE_URL", "")
    if url:
        return url.split("@")[-1] if "@" in url else "sqlite"
    pghost = os.environ.get("PGHOST")
    if pghost:
        return f"postgresql://{pghost}:{os.environ.get('PGPORT', '5432')}"
    return "sqlite"


def start():
    import uvicorn

    host = os.environ.get("SERVER_HOST", "0.0.0.0")
    port = int(os.environ.get("SERVER_PORT", "8000"))
    reload = os.environ.get("RELOAD", "false").lower() == "true"

    uvicorn.run(
        "httphive_backend.main:app",
        host=host,
        port=port,
        reload=reload,
    )


if __name__ == "__main__":
    start()