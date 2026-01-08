from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import router as api_router
from app.services.jobs import start_cleanup_task, stop_cleanup_task


STATIC_DIR = Path(__file__).parent / "static"
INDEX_HTML = STATIC_DIR / "index.html"


def create_app() -> FastAPI:
    app = FastAPI(title="DocCompressorWeb", version="1.0.0")

    app.include_router(api_router, prefix="/api")

    # Static assets (js/css). Keep index.html served from GET /
    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(str(INDEX_HTML))

    @app.on_event("startup")
    async def _startup():
        await start_cleanup_task()

    @app.on_event("shutdown")
    async def _shutdown():
        await stop_cleanup_task()

    return app


app = create_app()


