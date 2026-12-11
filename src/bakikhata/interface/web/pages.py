"""Serves the one-screen page and its static files.

The CSP blocks every origin but our own, so a stray script or image cannot load.
"""

from pathlib import Path
from typing import Final

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

WEB_DIR: Final = Path(__file__).parent
_CSP: Final = {"Content-Security-Policy": "default-src 'self'"}


def install_page(app: FastAPI) -> None:
    page = (WEB_DIR / "templates" / "index.html").read_text(encoding="utf-8")

    @app.get("/", include_in_schema=False)
    def index() -> HTMLResponse:
        return HTMLResponse(page, headers=_CSP)

    app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
