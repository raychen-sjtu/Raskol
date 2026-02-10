"""
替换引擎：按「最长优先」在正文中把人物名变体替换为标准实体 ID，并统计次数。
两阶段替换：先换成唯一占位符，再统一换成最终格式，避免「标签里的名字又被当变体」导致嵌套。
"""
from __future__ import annotations

# 占位符用不可见/罕见字符，避免与原文或变体重合
_PLACEHOLDER_PREFIX = "\u0001"
_PLACEHOLDER_SUFFIX = "\u0001"

# 默认最终格式：加粗。也可改为 "{std_id}" 仅保留【】内名字，更易读
DEFAULT_FORMAT = "**{std_id}**"


def _sort_variants_by_length_desc(variant_to_std: dict[str, str]) -> list[tuple[str, str]]:
    """按变体字符串长度降序排列，保证先替换长名称，避免短名把长名拆坏。"""
    pairs = list(variant_to_std.items())
    pairs.sort(key=lambda x: len(x[0]), reverse=True)
    return pairs


def replace_entities(
    text: str,
    variant_to_std: dict[str, str],
    format_tpl: str | None = None,
    display_map: dict[str, str] | None = None,
) -> tuple[str, dict[str, int]]:
    """
    在文本中按「最长匹配优先」将变体替换为格式化的标准 ID，并统计每个标准 ID 被替换的次数。
    使用两阶段替换，避免替换结果里再包含变体导致嵌套。

    Args:
        text: 原始正文。
        variant_to_std: 变体 -> 标准ID 的映射（由 mapper.build_variant_to_std 得到）。
        format_tpl: 最终展示模板，{std_id} 会被替换为标准 ID；与 display_map 二选一。
        display_map: 标准 ID -> 最终展示字符串；若提供则忽略 format_tpl，用于「仅短称」等模式。

    Returns:
        (替换后的全文, 统计字典 {标准ID: 出现次数})
    """
    ordered = _sort_variants_by_length_desc(variant_to_std)
    stats: dict[str, int] = {}

    unique_std_ids = list(dict.fromkeys(variant_to_std.values()))
    std_id_to_placeholder: dict[str, str] = {}
    for i, std_id in enumerate(unique_std_ids):
        std_id_to_placeholder[std_id] = f"{_PLACEHOLDER_PREFIX}E{i}{_PLACEHOLDER_SUFFIX}"

    result = text
    for variant, std_id in ordered:
        if not variant:
            continue
        ph = std_id_to_placeholder[std_id]
        count = result.count(variant)
        if count > 0:
            stats[std_id] = stats.get(std_id, 0) + count
        result = result.replace(variant, ph)

    # 阶段二：占位符 -> 最终展示（优先用 display_map，否则 format_tpl）
    tpl = format_tpl if format_tpl is not None else DEFAULT_FORMAT
    for std_id, ph in std_id_to_placeholder.items():
        if display_map is not None and std_id in display_map:
            result = result.replace(ph, display_map[std_id])
        else:
            result = result.replace(ph, tpl.format(std_id=std_id))

    return result, stats


def print_replacement_summary(stats: dict[str, int]) -> None:
    """在控制台打印每个标准实体被替换次数的汇总表。"""
    if not stats:
        return
    total = sum(stats.values())
    max_id_len = max(len(k) for k in stats)
    max_count_len = max(len(str(v)) for v in stats.values())
    line = f"  {{id:<{max_id_len}}}  {{count:>{max_count_len}}}"
    print("\n  [实体替换统计]")
    print(line.format(id="标准ID", count="次数"))
    print("  " + "-" * (max_id_len + max_count_len + 2))
    for std_id, count in sorted(stats.items(), key=lambda x: -x[1]):
        print(line.format(id=std_id, count=count))
    print("  " + "-" * (max_id_len + max_count_len + 2))
    print(line.format(id="合计", count=total))
