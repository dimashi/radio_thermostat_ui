import os
from pathlib import Path

from server.web_asset_repository import WebAssetRepository


def _set_mtime(path: Path, seconds: int):
    timestamp_ns = seconds * 1_000_000_000
    os.utime(path, ns=(timestamp_ns, timestamp_ns))


def test_calculates_root_page_and_local_reference_versions(tmp_path):
    client_path = tmp_path / "client"
    root_page_path = client_path / "components" / "index.html"
    css_path = client_path / "css" / "site.css"
    js_path = client_path / "js" / "app.js"
    root_page_path.parent.mkdir(parents=True)
    css_path.parent.mkdir(parents=True)
    js_path.parent.mkdir(parents=True)
    root_page_path.write_text(
        '<link href="/css/site.css">'
        "<script src='/js/app.js?v=old'></script>"
        '<script src="https://example.com/external.js"></script>',
        encoding="utf-8",
    )
    css_path.write_text("body {}", encoding="utf-8")
    js_path.write_text("ready();", encoding="utf-8")
    _set_mtime(root_page_path, 10)
    _set_mtime(css_path, 11)
    _set_mtime(js_path, 12)

    repository = WebAssetRepository(client_path, root_page_path)

    assert repository.versioned_root_page.version == "12"
    assert repository.versioned_root_page.reference_versions == {
        "css/site.css": "11",
        "js/app.js": "12",
    }
    assert len(repository.versioned_root_page.references) == 2


def test_stream_root_page_rewrites_local_urls_only(tmp_path):
    client_path = tmp_path / "client"
    root_page_path = client_path / "index.html"
    css_path = client_path / "css" / "site.css"
    js_path = client_path / "js" / "app.js"
    css_path.parent.mkdir(parents=True)
    js_path.parent.mkdir(parents=True)
    root_page_path.write_text(
        '<link href="/css/site.css?theme=dark&amp;v=old#preview">'
        '<script src="/js/app.js"></script>'
        '<img src="https://example.com/image.svg">',
        encoding="utf-8",
    )
    css_path.write_text("body {}", encoding="utf-8")
    js_path.write_text("ready();", encoding="utf-8")
    _set_mtime(css_path, 21)
    _set_mtime(js_path, 22)

    repository = WebAssetRepository(client_path, root_page_path)

    rendered = b"".join(repository.stream_root_page()).decode("utf-8")

    assert 'href="/css/site.css?theme=dark&amp;v=21#preview"' in rendered
    assert 'src="/js/app.js?v=22"' in rendered
    assert 'src="https://example.com/image.svg"' in rendered


def test_stream_root_page_uses_construction_snapshot(tmp_path):
    client_path = tmp_path / "client"
    root_page_path = client_path / "index.html"
    css_path = client_path / "site.css"
    client_path.mkdir()
    root_page_path.write_text('<link href="/site.css">old', encoding="utf-8")
    css_path.write_text("body {}", encoding="utf-8")
    _set_mtime(root_page_path, 30)
    _set_mtime(css_path, 31)

    repository = WebAssetRepository(client_path, root_page_path)
    root_page_path.write_text('<link href="/site.css">new', encoding="utf-8")
    _set_mtime(css_path, 32)

    rendered = b"".join(repository.stream_root_page()).decode("utf-8")

    assert rendered == '<link href="/site.css?v=31">old'
    assert repository.versioned_root_page.version == "31"
