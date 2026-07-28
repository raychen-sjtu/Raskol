#!/usr/bin/env python3
"""Build the five ready-to-read Chinese TXT editions."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.catalog import canonicalize, load_catalog, validate_catalog

SOURCE_DIR = ROOT / ".cache" / "sources-zh"
OUTPUT_DIR = ROOT / "library"
BUNDLE_PATH = OUTPUT_DIR / "raskol-dostoevsky-zh-5.zip"


def reader_header(book: dict) -> str:
    source = book["source"]
    return "\n".join(
        [
            "RASKOL 中文人名统一阅读版",
            f"《{book['title_zh']}》 / {book['title']}",
            "费奥多尔·陀思妥耶夫斯基",
            f"{source['translator']} 译",
            "",
            "处理说明：同一人物的全名、父称和昵称已统一为一个稳定称呼。",
            "正文、段落和叙事顺序不作改写。",
            f"底本：{source['provider']}《{source['edition_title']}》",
            f"ISBN：{source['isbn']}",
            f"来源：{source['url']}",
            "",
            "—" * 36,
            "",
        ]
    )


def build_book(book: dict, source_dir: Path) -> dict:
    source_path = source_dir / f"{book['slug']}.txt"
    if not source_path.exists() or source_path.stat().st_size == 0:
        raise FileNotFoundError(
            f"缺少中文底本：{source_path}\n"
            "请先运行 python scripts/extract_chinese_sources.py <九卷合集.zip>"
        )

    source_text = source_path.read_text(encoding="utf-8-sig")
    cleaned, stats = canonicalize(source_text, book)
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
        "translator": book["source"]["translator"],
        "language": book["source"]["language"],
        "bytes": len(raw),
        "characters": len(final_text),
        "name_mentions": sum(stats.values()),
        "entities_matched": sum(1 for count in stats.values() if count),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
    }


def build_bundle(catalog: dict) -> dict | None:
    files = [(book, ROOT / book["output"]) for book in catalog["books"]]
    if any(not path.exists() for _, path in files):
        return None
    with zipfile.ZipFile(BUNDLE_PATH, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for index, (book, path) in enumerate(files, start=1):
            bundle.write(
                path,
                arcname=f"{index:02d}-《{book['title_zh']}》-Raskol中文阅读版.txt",
            )
    raw = BUNDLE_PATH.read_bytes()
    return {
        "output": str(BUNDLE_PATH.relative_to(ROOT)),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "book_count": len(files),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=SOURCE_DIR,
        help="包含 <slug>.txt 中文底本的目录",
    )
    parser.add_argument("--book", action="append", dest="books", help="只构建指定 slug")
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
        raise SystemExit(f"未知书目。可用 slug：{known}")

    results = []
    for book in selected:
        result = build_book(book, args.source_dir)
        results.append(result)
        print(f"已生成 {result['output']}（统一 {result['name_mentions']:,} 处人名）")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = OUTPUT_DIR / "manifest.json"
    existing = {"schema_version": 1, "language": "zh-CN", "books": []}
    if manifest_path.exists() and args.books:
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
    by_slug = {item["slug"]: item for item in existing.get("books", [])}
    by_slug.update({item["slug"]: item for item in results})
    ordered = [
        by_slug[book["slug"]]
        for book in catalog["books"]
        if book["slug"] in by_slug
    ]
    manifest = {
        "schema_version": 1,
        "language": "zh-CN",
        "books": ordered,
        "bundle": build_bundle(catalog),
    }
    manifest_path.write_text(
        json.dumps(
            manifest,
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    if manifest["bundle"]:
        print(f"已打包 {manifest['bundle']['output']}")


if __name__ == "__main__":
    main()
