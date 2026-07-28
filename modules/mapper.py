"""
映射模块：维护「标准实体 ID ↔ 名称变体」的映射，供抽取结果与替换引擎使用。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_mapping_from_dict(data: dict[str, list[str]]) -> dict[str, list[str]]:
    """
    从已解析的字典加载映射，确保值为字符串列表。

    Args:
        data: 形如 {"【男主·罗佳】": ["罗佳", ...], ...}

    Returns:
        规范化后的同一结构字典。
    """
    out: dict[str, list[str]] = {}
    for std_id, variants in data.items():
        if isinstance(variants, list):
            out[str(std_id)] = [str(v) for v in variants if v]
        else:
            out[str(std_id)] = []
    return out


def load_mapping_from_file(path: Path | str) -> dict[str, list[str]]:
    """
    从 JSON 文件加载实体映射。若文件不存在或格式错误，返回空字典。

    Args:
        path: mapping.json 的路径。

    Returns:
        标准 ID -> 变体列表 的字典。
    """
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        raw: Any = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return load_mapping_from_dict(raw)
    except (json.JSONDecodeError, OSError):
        pass
    return {}


def build_variant_to_std(
    mapping: dict[str, list[str]],
    *,
    strict: bool = False,
) -> dict[str, str]:
    """
    由「标准ID -> 变体列表」反查得到「变体 -> 标准ID」。
    同一变体若属于多个标准ID，以首次出现的为准（通常应保证变体不重复）。

    Args:
        mapping: extract_entities 或 mapping.json 的结构。

    Returns:
        {"罗佳": "【男主·罗佳】", "拉斯柯尔尼科夫": "【男主·罗佳】", ...}
    """
    variant_to_std: dict[str, str] = {}
    conflicts: list[str] = []
    for std_id, variants in mapping.items():
        for v in variants:
            v = v.strip()
            if not v:
                continue
            owner = variant_to_std.get(v)
            if owner is not None and owner != std_id:
                conflicts.append(f"{v!r}: {owner!r} / {std_id!r}")
                continue
            variant_to_std[v] = std_id
    if strict and conflicts:
        raise ValueError("名称变体同时属于多个人物：\n" + "\n".join(conflicts))
    return variant_to_std
