#!/usr/bin/env python3
"""Build the five ready-to-read TXT editions from Project Gutenberg sources."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.catalog import canonicalize, load_catalog, validate_catalog

CACHE_DIR = ROOT / ".cache" / "sources"
OUTPUT_DIR = ROOT / "library"
USER_AGENT = "Raskol/2.0 (+https://github.com/raychen-sjtu/Raskol)"


def download(url: str, destination: Path, attempts: int = 20) -> Path:
    """Download with byte-range resume; Gutenberg occasionally closes long streams."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, attempts + 1):
        offset = destination.stat().st_size if destination.exists() else 0
        headers = {"User-Agent": USER_AGENT}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        request = urllib.request.Request(url, headers=headers)
        mode = "ab"
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                if offset and response.status == 200:
                    mode = "wb"
                    offset = 0
                with destination.open(mode) as output:
                    while chunk := response.read(64 * 1024):
                        output.write(chunk)
            text_tail = destination.read_bytes()[-4096:].decode("utf-8", errors="ignore")
            if "END OF THE PROJECT GUTENBERG EBOOK" in text_tail.upper():
                return destination
        except (OSError, urllib.error.URLError) as exc:
            if attempt == attempts:
                raise RuntimeError(f"Could not download {url}: {exc}") from exc
            time.sleep(min(attempt, 3))
    raise RuntimeError(f"Incomplete download after {attempts} attempts: {url}")


def strip_gutenberg_wrapper(text: str) -> str:
    """Keep the book and remove Gutenberg's distribution header/license footer."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    start = re.search(
        r"^\*{3}\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
        text,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    end = re.search(
        r"^\*{3}\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*{3}\s*$",
        text,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    if not start or not end or end.start() <= start.end():
        raise ValueError("Project Gutenberg START/END markers were not found")
    body = text[start.end() : end.start()]
    return re.sub(r"\n{4,}", "\n\n\n", body).strip()


def reader_header(book: dict) -> str:
    source = book["source"]
    return "\n".join(
        [
            "RASKOL READER EDITION",
            f"{book['title']} / 《{book['title_zh']}》",
            "Fyodor Dostoevsky",
            f"Translated by {source['translator']}",
            "",
            "This edition canonicalizes the main characters’ full names,",
            "patronymics, nicknames, and older transliterations into one",
            "consistent reading name. The story itself is unchanged.",
            "",
            f"Source: {source['provider']} eBook #{source['ebook_id']}",
            source["url"],
            f"Rights note: {source['rights']}. Check the law where you live.",
            "",
            "—" * 36,
            "",
        ]
    )


def build_book(book: dict, source_dir: Path | None) -> dict:
    source_path = (
        source_dir / f"{book['slug']}.txt"
        if source_dir
        else CACHE_DIR / f"{book['slug']}.txt"
    )
    if not source_path.exists() or source_path.stat().st_size == 0:
        if source_dir:
            raise FileNotFoundError(source_path)
        download(book["source"]["txt_url"], source_path)

    source_text = source_path.read_text(encoding="utf-8-sig")
    body = strip_gutenberg_wrapper(source_text)
    cleaned, stats = canonicalize(body, book)
    output_path = ROOT / book["output"]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    final_text = reader_header(book) + cleaned.rstrip() + "\n"
    output_path.write_text(final_text, encoding="utf-8")
    raw = final_text.encode("utf-8")
    return {
        "slug": book["slug"],
        "title": book["title"],
        "title_zh": book["title_zh"],
        "output": book["output"],
        "bytes": len(raw),
        "characters": len(final_text),
        "name_mentions": sum(stats.values()),
        "entities_matched": sum(1 for count in stats.values() if count),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, help="Use already downloaded <slug>.txt files")
    parser.add_argument("--book", action="append", dest="books", help="Build only this slug")
    args = parser.parse_args()

    catalog = load_catalog()
    errors = validate_catalog(catalog)
    if errors:
        raise SystemExit("Catalog errors:\n- " + "\n- ".join(errors))

    selected = [
        book for book in catalog["books"] if not args.books or book["slug"] in args.books
    ]
    if args.books and len(selected) != len(set(args.books)):
        known = ", ".join(book["slug"] for book in catalog["books"])
        raise SystemExit(f"Unknown book slug. Available: {known}")

    results = []
    for book in selected:
        result = build_book(book, args.source_dir)
        results.append(result)
        print(f"built {result['output']} ({result['name_mentions']:,} name mentions)")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = OUTPUT_DIR / "manifest.json"
    existing = {"schema_version": 1, "books": []}
    if manifest_path.exists() and args.books:
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
    by_slug = {item["slug"]: item for item in existing["books"]}
    by_slug.update({item["slug"]: item for item in results})
    ordered = [
        by_slug[book["slug"]]
        for book in catalog["books"]
        if book["slug"] in by_slug
    ]
    manifest_path.write_text(
        json.dumps({"schema_version": 1, "books": ordered}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
