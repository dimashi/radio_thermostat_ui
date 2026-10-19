import os

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server import web_routes


def _timestamp(path):
    return str(path.stat().st_mtime_ns // 1_000_000_000)


def _page_url(page_path, css_path, js_path):
    page_version = max(
        path.stat().st_mtime_ns for path in (page_path, css_path, js_path)
    ) // 1_000_000_000
    return f"{web_routes.VERSIONED_PAGE_PREFIX}{page_version}"


def test_page_and_asset_urls_change_when_content_changes(tmp_path, monkeypatch):
    page_path = tmp_path / "scheduler.html"
    css_path = tmp_path / "scheduler.css"
    js_path = tmp_path / "scheduler.js"
    page_path.write_text(
        '<link rel="stylesheet" href="/css/scheduler.css?v={{CSS_VERSION}}">'
        '<script src="/js/scheduler.js?v={{JS_VERSION}}"></script>',
        encoding="utf-8",
    )
    css_path.write_text("body { color: black; }", encoding="utf-8")
    js_path.write_text("const ready = true;", encoding="utf-8")
    monkeypatch.setattr(web_routes, "PAGE_PATH", page_path)
    monkeypatch.setattr(web_routes, "CSS_PATH", css_path)
    monkeypatch.setattr(web_routes, "JS_PATH", js_path)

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
        assert current_url == _page_url(page_path, css_path, js_path)
        assert f"/css/scheduler.css?v={_timestamp(css_path)}" in page_response.text
        assert f"/js/scheduler.js?v={_timestamp(js_path)}" in page_response.text

        for changed_path in (css_path, js_path, page_path):
            newest_timestamp = max(
                path.stat().st_mtime_ns for path in (page_path, css_path, js_path)
            )
            changed_timestamp = newest_timestamp + 1_000_000_000
            changed_path.write_text(changed_path.read_text() + "\nupdated", encoding="utf-8")
            os.utime(changed_path, ns=(changed_timestamp, changed_timestamp))
            redirect = client.get("/", follow_redirects=False)
            next_url = redirect.headers["location"]
            assert next_url != current_url
            assert next_url.startswith(web_routes.VERSIONED_PAGE_PREFIX)
            assert next_url.removeprefix(web_routes.VERSIONED_PAGE_PREFIX).isdecimal()
            current_url = next_url

            page_response = client.get(current_url)
            assert current_url == _page_url(page_path, css_path, js_path)
            assert f"/css/scheduler.css?v={_timestamp(css_path)}" in page_response.text
            assert f"/js/scheduler.js?v={_timestamp(js_path)}" in page_response.text