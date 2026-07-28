"""Catalog loading and canonicalization helpers shared by the app and builder."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from modules.mapper import build_variant_to_std
from modules.replacer import replace_entities

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "library.json"
MANIFEST_PATH = ROOT / "library" / "manifest.json"


def load_catalog(path: Path = CATALOG_PATH) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("books"), list):
        raise ValueError(f"Unsupported catalog: {path}")
    return data


def load_manifest(path: Path = MANIFEST_PATH) -> dict[str, Any]:
    if not path.exists():
        return {"books": []}
    return json.loads(path.read_text(encoding="utf-8"))


def get_book(slug: str, catalog: dict[str, Any] | None = None) -> dict[str, Any]:
    catalog = catalog or load_catalog()
    for book in catalog["books"]:
        if book["slug"] == slug:
            return book
    raise KeyError(slug)


def maps_for_book(book: dict[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    mapping: dict[str, list[str]] = {}
    display: dict[str, str] = {}
    for entity in book["entities"]:
        entity_id = entity["id"]
        canonical = entity["canonical"]
        aliases = list(
            dict.fromkeys(
                [
                    canonical,
                    *entity["aliases"],
                    *entity.get("variants_other_editions", []),
                ]
            )
        )
        mapping[entity_id] = aliases
        display[entity_id] = canonical
    return build_variant_to_std(mapping, strict=True), display


def canonicalize(text: str, book: dict[str, Any]) -> tuple[str, dict[str, int]]:
    variant_to_entity, display = maps_for_book(book)
    return replace_entities(text, variant_to_entity, display_map=display)


def validate_catalog(catalog: dict[str, Any] | None = None) -> list[str]:
    catalog = catalog or load_catalog()
    errors: list[str] = []
    slugs: set[str] = set()
    for book in catalog["books"]:
        slug = book.get("slug", "")
        if not slug or slug in slugs:
            errors.append(f"invalid or duplicate slug: {slug!r}")
        slugs.add(slug)
        try:
            maps_for_book(book)
        except (KeyError, TypeError, ValueError) as exc:
            errors.append(f"{slug}: {exc}")
        for entity in book.get("entities", []):
            aliases = [
                *entity.get("aliases", []),
                *entity.get("variants_other_editions", []),
            ]
            if any(len(alias.strip()) < 2 for alias in aliases):
                errors.append(f"{slug}/{entity.get('id')}: alias shorter than 2 characters")
    return errors
