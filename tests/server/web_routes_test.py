import os

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server import web_asset_repository, web_routes


def test_page_and_asset_urls_change_when_content_changes(tmp_path, monkeypatch):
    client_path = tmp_path / "client"
    page_path = client_path / "components" / "scheduler.html"
    css_path = client_path / "css" / "scheduler.css"
    js_path = client_path / "js" / "scheduler.js"
    image_path = client_path / "assets" / "flame.svg"
    page_path.parent.mkdir(parents=True)
    css_path.parent.mkdir(parents=True)
    js_path.parent.mkdir(parents=True)
    image_path.parent.mkdir(parents=True)
    page_path.write_text(
        '<link rel="stylesheet" href="/css/scheduler.css?theme=auto">'
        '<script src="/js/scheduler.js"></script>'
        '<img src="/assets/flame.svg?v=old">'
        '<script src="https://example.com/external.js"></script>',
        encoding="utf-8",
    )
    css_path.write_text("body { color: black; }", encoding="utf-8")
    js_path.write_text("const ready = true;", encoding="utf-8")
    image_path.write_text("<svg></svg>", encoding="utf-8")
    monkeypatch.setattr(web_routes, "CLIENT_PATH", client_path)
    monkeypatch.setattr(web_routes, "ROOT_PAGE_PATH", page_path)
    dependency_paths = [css_path, js_path, image_path]
    original_find_references = web_asset_repository.find_local_html_references
    find_references_calls = 0

    def count_find_references(content):
        nonlocal find_references_calls
        find_references_calls += 1
        return original_find_references(content)

    monkeypatch.setattr(
        web_asset_repository,
        "find_local_html_references",
        count_find_references,
    )

    app = FastAPI()
    app.include_router(web_routes.router)
    with TestClient(app) as client:
        redirect = client.get("/", follow_redirects=False)
        assert redirect.status_code == 307
        assert redirect.headers["cache-control"] == "no-cache"
        current_url = redirect.headers["location"]

        page_response = client.get(current_url)
        assert page_response.status_code == 200
        assert page_response.headers["cache-control"] == (
            "public, max-age=31536000, immutable"
        )
        assert find_references_calls == 1
        assert web_routes._asset_repository is None

        for call_number, changed_path in enumerate((*dependency_paths, page_path), start=2):
            newest_timestamp = max(
                path.stat().st_mtime_ns for path in (page_path, *dependency_paths)
            )
            changed_timestamp = newest_timestamp + 1_000_000_000
            changed_path.write_text(changed_path.read_text() + "\nupdated", encoding="utf-8")
            os.utime(changed_path, ns=(changed_timestamp, changed_timestamp))
            redirect = client.get("/", follow_redirects=False)
            assert find_references_calls == call_number
            next_url = redirect.headers["location"]
            assert next_url != current_url
            assert next_url.startswith(web_routes.VERSIONED_ROOT_PAGE_PREFIX)
            assert next_url.removeprefix(web_routes.VERSIONED_ROOT_PAGE_PREFIX).isdecimal()
            current_url = next_url

            page_response = client.get(current_url)
            assert page_response.status_code == 200
            assert page_response.headers["cache-control"] == (
                "public, max-age=31536000, immutable"
            )
            assert web_routes._asset_repository is None