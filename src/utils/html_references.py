from __future__ import annotations

import re
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

_REFERENCE_ATTRIBUTE_PATTERN = re.compile(
    r"(?<![\w:-])(?P<attribute>src|href)\s*=\s*"
    r"(?P<quote>[\"'])(?P<url>.*?)(?P=quote)",
    re.IGNORECASE | re.DOTALL,
)


@dataclass(frozen=True)
class LocalHtmlReference:
    value: str
    path: str
    start: int
    end: int


class _ReferenceParser(HTMLParser):
    def __init__(self, content: str):
        super().__init__(convert_charrefs=False)
        self.content = content
        self.references: list[LocalHtmlReference] = []
        self.line_starts = [0]
        self.line_starts.extend(
            index + 1 for index, character in enumerate(content) if character == "\n"
        )

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]):
        self._collect_references()

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]):
        self._collect_references()

    def _collect_references(self):
        start_tag = self.get_starttag_text()
        if start_tag is None:
            return

        line, column = self.getpos()
        absolute_start = self.line_starts[line - 1] + column
        for match in _REFERENCE_ATTRIBUTE_PATTERN.finditer(start_tag):
            value = match.group("url")
            parsed = urlsplit(unescape(value))
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue

            path = unquote(parsed.path).lstrip("/")
            if not path:
                continue

            self.references.append(
                LocalHtmlReference(
                    value=value,
                    path=path,
                    start=absolute_start + match.start("url"),
                    end=absolute_start + match.end("url"),
                )
            )


def find_local_html_references(content: str) -> list[LocalHtmlReference]:
    """Find local src and href values in HTML, with their source positions."""
    parser = _ReferenceParser(content)
    parser.feed(content)
    parser.close()
    return parser.references