from __future__ import annotations

from dataclasses import dataclass
from html import escape, unescape
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from utils.html_references import LocalHtmlReference, find_local_html_references


@dataclass(frozen=True)
class VersionedRootPage:
    version: str
    content: str
    references: tuple[LocalHtmlReference, ...]
    reference_versions: dict[str, str]


class WebAssetRepository:
    def __init__(self, client_path: Path, root_page_path: Path):
        self.client_path = client_path
        self.root_page_path = root_page_path
        self.versioned_root_page = self._build_versioned_root_page()

    def _build_versioned_root_page(self) -> VersionedRootPage:
        content = self.root_page_path.read_text(encoding="utf-8")
        references = tuple(find_local_html_references(content))
        reference_versions: dict[str, str] = {}
        dependency_paths = {self.root_page_path}
        for reference in references:
            dependency = self._resolve_client_reference(reference.path)
            if dependency is None:
                continue
            dependency_paths.add(dependency)
            reference_versions[reference.path] = self._timestamp(dependency)

        version = str(
            max(path.stat().st_mtime_ns for path in dependency_paths)
            // 1_000_000_000
        )
        return VersionedRootPage(
            version,
            content,
            references,
            reference_versions,
        )

    def stream_root_page(self):
        content = self.versioned_root_page.content
        for reference in reversed(self.versioned_root_page.references):
            version = self.versioned_root_page.reference_versions.get(reference.path)
            if version is None:
                continue
            content = (
                content[:reference.start]
                + self._versioned_reference_value(reference, version)
                + content[reference.end:]
            )
        yield content.encode("utf-8")

    def _resolve_client_reference(self, path: str) -> Path | None:
        client_path = self.client_path.resolve()
        resolved = (client_path / path).resolve()
        try:
            resolved.relative_to(client_path)
        except ValueError:
            return None
        return resolved if resolved.is_file() else None

    @staticmethod
    def _timestamp(path: Path) -> str:
        return str(path.stat().st_mtime_ns // 1_000_000_000)

    @staticmethod
    def _versioned_reference_value(
        reference: LocalHtmlReference,
        version: str,
    ) -> str:
        parsed = urlsplit(unescape(reference.value))
        query = [(key, value) for key, value in parse_qsl(parsed.query) if key != "v"]
        query.append(("v", version))
        return escape(
            urlunsplit(
                (parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment)
            ),
            quote=True,
        )