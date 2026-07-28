#!/usr/bin/env python3
"""Extract five Chinese books from the Shanghai Translation omnibus EPUB."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.epub import epub_metadata, epub_spine_documents

BOOK_RANGES = {
    "the-house-of-the-dead": (68, 94),
    "crime-and-punishment": (94, 103),
    "the-idiot": (103, 119),
    "demons": (119, 152),
    "brothers-karamazov": (191, 228),
}


def choose_omnibus(root: Path) -> Path:
    epubs = list(root.rglob("*.epub"))
    if len(epubs) != 1:
        names = ", ".join(path.name for path in epubs) or "none"
        raise ValueError(f"expected one omnibus EPUB, found {names}")
    return epubs[0]


def part_number(href: str) -> int | None:
    stem = Path(href).stem
    if not stem.startswith("part") or not stem[4:].isdigit():
        return None
    return int(stem[4:])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / ".cache" / "sources-zh",
    )
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="raskol-zh-") as temp:
        temp_path = Path(temp)
        with zipfile.ZipFile(args.archive) as archive:
            archive.extractall(temp_path)
        epub_path = choose_omnibus(temp_path)
        documents = epub_spine_documents(epub_path)
        metadata: dict[str, dict[str, object]] = {}
        for slug, (start, stop) in BOOK_RANGES.items():
            selected = [
                text
                for href, text in documents
                if (number := part_number(href)) is not None and start <= number < stop
            ]
            if not selected:
                raise ValueError(f"{slug}: no spine documents in parts {start}–{stop - 1}")
            destination = args.output_dir / f"{slug}.txt"
            destination.write_text("\n\n".join(selected).strip() + "\n", encoding="utf-8")
            metadata[slug] = {
                **epub_metadata(epub_path),
                "part_start": start,
                "part_end": stop - 1,
            }
            print(f"{slug}: parts {start}–{stop - 1} -> {destination}")
        (args.output_dir / "metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
