"""Small CLI for canonicalizing a local TXT with the curated mappings."""
from __future__ import annotations

import argparse
from pathlib import Path

from modules.catalog import canonicalize, get_book, load_catalog


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "big5"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", errors="replace")


def main() -> None:
    catalog = load_catalog()
    slugs = [book["slug"] for book in catalog["books"]]
    parser = argparse.ArgumentParser(description="Canonicalize Dostoevsky character names")
    parser.add_argument("input", type=Path)
    parser.add_argument("--book", required=True, choices=slugs)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    output = args.output or args.input.with_name(f"{args.input.stem}-raskol.txt")
    cleaned, stats = canonicalize(read_text(args.input), get_book(args.book, catalog))
    output.write_text(cleaned, encoding="utf-8")
    print(f"{output} — {sum(stats.values()):,} name mentions")


if __name__ == "__main__":
    main()
