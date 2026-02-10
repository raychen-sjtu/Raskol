"""
实体抽取模块：从文本中抽取人物名及各种变体。
支持 Mock 模式（硬编码字典）与真实 LLM 调用。
"""
from __future__ import annotations

import json
from typing import Any

# 硬编码实体字典（USE_MOCK_LLM=True 时直接返回）
MOCK_ENTITY_DICT: dict[str, list[str]] = {
    "【男主·罗佳】": [
        "罗季昂·罗曼诺维奇·拉斯柯尔尼科夫",
        "罗季昂·罗曼诺维奇",
        "拉斯柯尔尼科夫",
        "罗佳",
        "罗季昂",
        "拉斯科利尼科夫",
    ],
    "【女主·索尼娅】": [
        "索菲雅·谢苗诺夫娜·马尔美拉多娃",
        "索菲雅·谢苗诺夫娜",
        "索尼娅",
        "索涅奇卡",
    ],
    "【妹妹·杜尼雅】": [
        "阿夫多季雅·罗曼诺夫娜·拉斯柯尔尼科娃",
        "阿夫多季雅·罗曼诺夫娜",
        "杜尼雅",
        "杜涅奇卡",
    ],
    "【基友·拉祖米欣】": [
        "德米特里·普罗科菲伊奇·拉祖米欣",
        "德米特里·普罗科菲伊奇",
        "拉祖米欣",
    ],
    "【警探·波尔菲里】": ["波尔菲里·彼得罗维奇", "波尔菲里"],
    "【渣男·斯维德里盖洛夫】": [
        "阿尔卡季·伊万诺维奇·斯维德里盖洛夫",
        "斯维德里盖洛夫",
    ],
    "【当铺老太】": ["阿廖娜·伊万诺夫娜", "老太婆", "阿廖娜"],
}


def extract_entities(text_chunk: str, use_mock: bool = True) -> dict[str, list[str]]:
    """
    从文本片段中抽取「标准实体 ID -> 名称变体列表」的映射。

    Args:
        text_chunk: 待分析的原文片段。
        use_mock: 若为 True，忽略 text_chunk，直接返回硬编码字典；否则调用 LLM。

    Returns:
        形如 {"【男主·罗佳】": ["罗佳", "拉斯柯尔尼科夫", ...], ...} 的字典。
    """
    if use_mock:
        return dict(MOCK_ENTITY_DICT)

    # 真实 LLM 分支（OpenAI 兼容 API）
    return _extract_entities_via_llm(text_chunk)


def _extract_entities_via_llm(text_chunk: str) -> dict[str, list[str]]:
    """
    调用 LLM 从文本中抽取人物名及变体，返回标准 ID -> 变体列表。
    若未配置 API 或调用失败，则回退为 Mock 字典。
    """
    try:
        import os
        import httpx

        api_base = os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1").rstrip("/")
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            return dict(MOCK_ENTITY_DICT)

        prompt = f"""你是一位俄国文学专家。请从下面《罪与罚》的文本片段中，提取所有出现的人物名称及其变体（全名、父称、昵称等），输出为 JSON。
格式要求：{{"标准ID": ["变体1", "变体2", ...]}}，标准ID用【角色·简称】形式，例如【男主·罗佳】。
只输出合法 JSON，不要其他说明。

文本片段：
---
{text_chunk[:6000]}
---"""

        resp = httpx.post(
            f"{api_base}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": "gpt-4o-mini", "messages": [{"role": "user", "content": prompt}]},
            timeout=60.0,
        )
        resp.raise_for_status()
        data = resp.json()
        content = (data.get("choices") or [{}])[0].get("message", {}).get("content", "{}")
        out: dict[str, list[str]] = json.loads(content.strip())
        return out if isinstance(out, dict) else dict(MOCK_ENTITY_DICT)
    except Exception:
        return dict(MOCK_ENTITY_DICT)
