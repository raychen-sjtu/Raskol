"""Safe, single-pass name replacement.

The original implementation repeatedly called ``str.replace``.  That was fast,
but aliases such as ``Ivan`` could be replaced inside ``Ivanovitch`` and a
replacement could accidentally be processed again.  This module compiles one
longest-first regular expression and performs exactly one pass.
"""
from __future__ import annotations

import re
from collections.abc import Mapping

DEFAULT_FORMAT = "{std_id}"
_LATIN_EDGE = r"A-Za-zÀ-ÖØ-öø-ÿĀ-ž"


def _sort_variants_by_length_desc(
    variant_to_std: Mapping[str, str],
) -> list[tuple[str, str]]:
    """Return deterministic longest-first alias pairs."""
    return sorted(
        ((variant.strip(), std_id) for variant, std_id in variant_to_std.items() if variant.strip()),
        key=lambda pair: (-len(pair[0]), pair[0]),
    )


def _alias_pattern(alias: str) -> str:
    """Add word edges to Latin aliases without breaking Chinese names."""
    escaped = re.escape(alias)
    if re.match(fr"^[{_LATIN_EDGE}]", alias):
        escaped = fr"(?<![{_LATIN_EDGE}]){escaped}"
    if re.search(fr"[{_LATIN_EDGE}]$", alias):
        escaped = fr"{escaped}(?![{_LATIN_EDGE}])"
    return escaped


def replace_entities(
    text: str,
    variant_to_std: Mapping[str, str],
    format_tpl: str | None = None,
    display_map: Mapping[str, str] | None = None,
) -> tuple[str, dict[str, int]]:
    """Replace aliases in one non-cascading pass and return per-entity counts.

    Latin aliases use letter-aware edges, so ``Ivan`` does not alter
    ``Ivanovitch``.  CJK aliases remain literal matches because Chinese prose
    does not use whitespace word boundaries.
    """
    ordered = _sort_variants_by_length_desc(variant_to_std)
    if not ordered:
        return text, {}

    alias_lookup = {alias: std_id for alias, std_id in ordered}
    aliases = [alias for alias, _ in ordered]
    pattern = re.compile("|".join(_alias_pattern(alias) for alias in aliases))
    template = format_tpl if format_tpl is not None else DEFAULT_FORMAT
    stats: dict[str, int] = {}

    def replace(match: re.Match[str]) -> str:
        alias = match.group(0)
        std_id = alias_lookup[alias]
        stats[std_id] = stats.get(std_id, 0) + 1
        if display_map is not None and std_id in display_map:
            return display_map[std_id]
        return template.format(std_id=std_id)

    return pattern.sub(replace, text), stats


def print_replacement_summary(stats: Mapping[str, int]) -> None:
    """Print a compact replacement summary for the CLI."""
    if not stats:
        print("No matching names found.")
        return
    total = sum(stats.values())
    for std_id, count in sorted(stats.items(), key=lambda item: (-item[1], item[0])):
        print(f"{std_id}: {count}")
    print(f"Total: {total}")
