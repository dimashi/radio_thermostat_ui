from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import RedirectResponse, StreamingResponse

from server.web_asset_repository import WebAssetRepository

webRouter = APIRouter(tags=["Web Pages"])
router = webRouter

BASE_DIR = Path(__file__).parent.parent
CLIENT_PATH = BASE_DIR / "client"
ROOT_PAGE_PATH = BASE_DIR / "client/components/table_scheduler/scheduler.html"
VERSIONED_ROOT_PAGE_PREFIX = "/version/"
VERSIONED_ROOT_PAGE_ROUTE = f"{VERSIONED_ROOT_PAGE_PREFIX}{{version}}"


def _versioned_root_page_path(root_page_version: str) -> str:
    return f"{VERSIONED_ROOT_PAGE_PREFIX}{root_page_version}"


_asset_repository: WebAssetRepository | None = None


def _get_asset_repository(*, cache_for_followup: bool) -> WebAssetRepository:
    global _asset_repository

    repository = _asset_repository
    if cache_for_followup or repository is None:
        repository = WebAssetRepository(CLIENT_PATH, ROOT_PAGE_PATH)
    _asset_repository = repository if cache_for_followup else None
    return repository


@router.get("/", include_in_schema=False)
async def get_schedule_page():
    """Redirect to the timestamp-versioned schedule page."""
    root_page = _get_asset_repository(cache_for_followup=True).versioned_root_page
    response = RedirectResponse(_versioned_root_page_path(root_page.version))
    response.headers["Cache-Control"] = "no-cache"
    return response


@router.get(VERSIONED_ROOT_PAGE_ROUTE, include_in_schema=False)
async def get_versioned_schedule_page(version: str):
    """Stream the schedule page from its timestamp-versioned URL."""
    repository = _get_asset_repository(cache_for_followup=False)
    root_page = repository.versioned_root_page
    current_path = _versioned_root_page_path(root_page.version)
    if version != current_path.removeprefix(VERSIONED_ROOT_PAGE_PREFIX):
        response = RedirectResponse(current_path)
        response.headers["Cache-Control"] = "no-store"
        return response

    response = StreamingResponse(
        repository.stream_root_page(),
        media_type="text/html",
    )
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response