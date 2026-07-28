"""Minimal dependency-free EPUB text extraction."""
from __future__ import annotations

import html
import re
import zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET

_BLOCK_TAGS = {
    "address",
    "article",
    "aside",
    "blockquote",
    "br",
    "div",
    "figcaption",
    "figure",
    "footer",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "hr",
    "li",
    "main",
    "nav",
    "p",
    "pre",
    "section",
    "table",
    "td",
    "th",
    "tr",
}
_SKIP_TAGS = {"script", "style", "svg"}


class _TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in _SKIP_TAGS:
            self.skip_depth += 1
        elif not self.skip_depth and tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in _SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1
        elif not self.skip_depth and tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skip_depth:
            self.parts.append(data)

    def text(self) -> str:
        value = html.unescape("".join(self.parts)).replace("\xa0", " ")
        value = re.sub(r"[ \t]+\n", "\n", value)
        value = re.sub(r"\n[ \t]+", "\n", value)
        value = re.sub(r"[ \t]{2,}", " ", value)
        return re.sub(r"\n{3,}", "\n\n", value).strip()


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _read_opf(archive: zipfile.ZipFile) -> tuple[str, ET.Element]:
    container = ET.fromstring(archive.read("META-INF/container.xml"))
    rootfile = next(
        element
        for element in container.iter()
        if _local_name(element.tag) == "rootfile"
    )
    opf_path = rootfile.attrib["full-path"]
    return opf_path, ET.fromstring(archive.read(opf_path))


def epub_metadata(path: Path) -> dict[str, str]:
    with zipfile.ZipFile(path) as archive:
        _, package = _read_opf(archive)
        metadata: dict[str, str] = {}
        for element in package.iter():
            name = _local_name(element.tag)
            if name in {"title", "creator", "contributor", "publisher", "language"}:
                value = " ".join("".join(element.itertext()).split())
                if value and name not in metadata:
                    metadata[name] = value
        return metadata


def epub_spine_documents(path: Path) -> list[tuple[str, str]]:
    """Return readable EPUB spine documents as ``(href, text)`` pairs."""
    with zipfile.ZipFile(path) as archive:
        opf_path, package = _read_opf(archive)
        base = PurePosixPath(opf_path).parent

        manifest: dict[str, str] = {}
        for element in package.iter():
            if _local_name(element.tag) != "item":
                continue
            item_id = element.attrib.get("id")
            href = element.attrib.get("href")
            media_type = element.attrib.get("media-type", "")
            if item_id and href and ("html" in media_type or href.lower().endswith((".xhtml", ".html", ".htm"))):
                manifest[item_id] = str(base / href)

        spine = [
            element.attrib["idref"]
            for element in package.iter()
            if _local_name(element.tag) == "itemref" and element.attrib.get("idref")
        ]
        chapters: list[tuple[str, str]] = []
        for item_id in spine:
            href = manifest.get(item_id)
            if not href or href not in archive.namelist():
                continue
            parser = _TextParser()
            parser.feed(archive.read(href).decode("utf-8", errors="replace"))
            text = parser.text()
            if text:
                chapters.append((href, text))
        if not chapters:
            raise ValueError(f"No readable spine documents in {path}")
        return chapters


def epub_to_text(path: Path) -> str:
    """Extract EPUB spine documents in reading order."""
    return "\n\n".join(text for _, text in epub_spine_documents(path)).strip() + "\n"
