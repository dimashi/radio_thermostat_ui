from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import RedirectResponse, StreamingResponse

router = APIRouter(tags=["Web Pages"])

BASE_DIR = Path(__file__).parent.parent
PAGE_PATH = BASE_DIR / "client/components/table_scheduler/scheduler.html"
CSS_PATH = BASE_DIR / "client/css/scheduler.css"
JS_PATH = BASE_DIR / "client/js/scheduler.js"
VERSIONED_PAGE_PREFIX = "/version/"
VERSIONED_PAGE_ROUTE = f"{VERSIONED_PAGE_PREFIX}{{version}}"


def _timestamp(path: Path) -> str:
    return str(path.stat().st_mtime_ns // 1_000_000_000)


def _current_versions() -> tuple[str, str, str]:
    page_version = str(
        max(path.stat().st_mtime_ns for path in (PAGE_PATH, CSS_PATH, JS_PATH))
        // 1_000_000_000
    )
    css_version = _timestamp(CSS_PATH)
    js_version = _timestamp(JS_PATH)
    return page_version, css_version, js_version


def _versioned_page_path(versions: tuple[str, str, str]) -> str:
    return f"{VERSIONED_PAGE_PREFIX}{versions[0]}"


def _stream_schedule_page(css_version: str, js_version: str):
    replacements = {
        b"{{CSS_VERSION}}": css_version.encode("ascii"),
        b"{{JS_VERSION}}": js_version.encode("ascii"),
    }
    retained_bytes = max(map(len, replacements)) - 1
    pending = b""

    with PAGE_PATH.open("rb") as page_file:
        while chunk := page_file.read(4096):
            pending += chunk
            if len(pending) <= retained_bytes:
                continue

            safe_length = len(pending) - retained_bytes
            while True:
                previous_safe_length = safe_length
                for placeholder in replacements:
                    search_start = max(0, safe_length - len(placeholder) + 1)
                    boundary_crossing = pending.find(placeholder, search_start)
                    while boundary_crossing != -1 and boundary_crossing < safe_length:
                        if boundary_crossing + len(placeholder) > safe_length:
                            safe_length = boundary_crossing
                            break
                        search_start = boundary_crossing + 1
                        boundary_crossing = pending.find(placeholder, search_start)
                if safe_length == previous_safe_length:
                    break

            safe_chunk, pending = pending[:safe_length], pending[safe_length:]
            for placeholder, version in replacements.items():
                safe_chunk = safe_chunk.replace(placeholder, version)
            yield safe_chunk

    for placeholder, version in replacements.items():
        pending = pending.replace(placeholder, version)
    if pending:
        yield pending


@router.get("/", include_in_schema=False)
async def get_schedule_page():
    """Redirect to the timestamp-versioned schedule page."""
    response = RedirectResponse(_versioned_page_path(_current_versions()))
    response.headers["Cache-Control"] = "no-cache"
    return response


@router.get(VERSIONED_PAGE_ROUTE, include_in_schema=False)
async def get_versioned_schedule_page(version: str):
    """Stream the schedule page from its timestamp-versioned URL."""
    versions = _current_versions()
    current_path = _versioned_page_path(versions)
    if version != current_path.removeprefix(VERSIONED_PAGE_PREFIX):
        response = RedirectResponse(current_path)
        response.headers["Cache-Control"] = "no-store"
        return response

    response = StreamingResponse(
        _stream_schedule_page(css_version=versions[1], js_version=versions[2]),
        media_type="text/html",
    )
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response