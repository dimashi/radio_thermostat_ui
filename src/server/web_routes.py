import hashlib
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, RedirectResponse

router = APIRouter(tags=["Web Pages"])

BASE_DIR = Path(__file__).parent.parent
PAGE_PATH = BASE_DIR / "client/components/table_scheduler/scheduler.html"
CSS_PATH = BASE_DIR / "client/css/scheduler.css"
JS_PATH = BASE_DIR / "client/js/scheduler.js"


def _content_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()[:16]


def _render_schedule_page() -> str:
    page = PAGE_PATH.read_text(encoding="utf-8")
    css_version = _content_hash(CSS_PATH.read_bytes())
    js_version = _content_hash(JS_PATH.read_bytes())
    return page.replace("{{CSS_VERSION}}", css_version).replace(
        "{{JS_VERSION}}", js_version
    )


def _versioned_page_path(page: str) -> str:
    return f"/page/{_content_hash(page.encode('utf-8'))}"


@router.get("/", include_in_schema=False)
async def get_schedule_page():
    """Redirect to the content-versioned schedule page."""
    response = RedirectResponse(_versioned_page_path(_render_schedule_page()))
    response.headers["Cache-Control"] = "no-cache"
    return response


@router.get("/page/{version}", response_class=HTMLResponse, include_in_schema=False)
async def get_versioned_schedule_page(version: str):
    """Serve the schedule page at its content-versioned URL."""
    page = _render_schedule_page()
    current_path = _versioned_page_path(page)
    if version != current_path.removeprefix("/page/"):
        response = RedirectResponse(current_path)
        response.headers["Cache-Control"] = "no-store"
        return response

    response = HTMLResponse(page)
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response