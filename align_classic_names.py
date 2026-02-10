"""
经典名对齐脚本：用 AI 为当前书目选「经典+简短」称呼，写回 data/books.json 对应书的 classic 字段。
优先使用顺序：Ollama（本地免 key）→ OPENAI_API_KEY → 内置预设。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# 无 API 时的默认对齐（经典+简短），与 data/classic_names_presets.json 中「罪与罚」一致，作回退用
MOCK_ALIGNED = {
    "【男主·罗佳】": "拉斯柯尔尼科夫",
    "【女主·索尼娅】": "索菲亚",
    "【妹妹·杜尼雅】": "阿夫多季雅",
    "【基友·拉祖米欣】": "拉祖米欣",
    "【警探·波尔菲里】": "彼得罗维奇",
    "【渣男·斯维德里盖洛夫】": "斯维德里盖洛夫",
    "【当铺老太】": "阿廖娜",
}


def load_books() -> dict:
    """加载 data/books.json：{ 书名: { mapping, short, classic } }。"""
    path = ROOT / "data" / "books.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def get_preset_for_book(book_id: str) -> dict[str, str]:
    """取某一本书的经典名（来自 books.json 或 MOCK_ALIGNED）。"""
    books = load_books()
    book = books.get(book_id)
    if book and isinstance(book.get("classic"), dict):
        return book["classic"]
    return MOCK_ALIGNED if book_id == "罪与罚" else {}

PROMPT_TEMPLATE = """你是俄国文学专家。请为《罪与罚》中的以下角色选一个「既保留经典性又简短」的统一称呼，全书将用这个名字替代所有变体。

要求：
- 经典性：读者一看就知道是谁，符合常见译法/评论中的叫法。
- 简短：不要冗长全名，取名字或父称或姓里最经典的那一段即可。

参考示例（请按这种风格给其他角色取名）：
- 阿夫多季雅·罗曼诺夫娜 → 阿夫多季雅（保留名，去掉父称）
- 索菲雅·谢苗诺夫娜 → 索菲亚（通用译名，简短）
- 波尔菲里·彼得罗维奇 → 彼得罗维奇（用父称作经典简称）

角色标准ID：{std_id}
书中出现的所有名称变体：{variants}

只输出一个称呼（不要引号、不要解释），例如直接输出：阿夫多季雅"""


def load_mapping() -> dict[str, list[str]]:
    """从 books.json 当前书目取 mapping；无则用 extractor 的 mock。"""
    import config
    book_id = getattr(config, "BOOK_ID", "罪与罚")
    books = load_books()
    book = books.get(book_id)
    if book and isinstance(book.get("mapping"), dict):
        return {k: v if isinstance(v, list) else [] for k, v in book["mapping"].items()}
    from modules.extractor import MOCK_ENTITY_DICT
    return dict(MOCK_ENTITY_DICT)


def _ollama_available() -> tuple[str, str, str] | None:
    """若本机 Ollama 可用，返回 (api_base, api_key, model)；否则 None。免 key、本地。"""
    import urllib.request
    base = (os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
    if not base.endswith("/v1"):
        base = f"{base}/v1"
    model = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")
    try:
        root = base.replace("/v1", "")
        req = urllib.request.Request(f"{root}/api/tags")
        with urllib.request.urlopen(req, timeout=2) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode())
                models = data.get("models") or []
                if models and not os.environ.get("OLLAMA_MODEL"):
                    model = models[0].get("name", "qwen2.5:7b").split(":")[0]
                return (base, "ollama", model)
    except Exception:
        pass
    return None


def _openai_available() -> tuple[str, str, str] | None:
    """若设置了 OPENAI_API_KEY，返回 (api_base, api_key, model)；否则 None。"""
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        return None
    base = os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1").rstrip("/")
    return (base, key, "gpt-4o-mini")


def get_llm_backend() -> tuple[str, str, str] | None:
    """优先 Ollama（免费本地）→ OpenAI；无则返回 None，用内置默认。"""
    return _ollama_available() or _openai_available()


def ask_llm_for_one_name(
    std_id: str,
    variants: list[str],
    backend: tuple[str, str, str] | None,
) -> str:
    """调用 OpenAI 兼容 API（含 Ollama），返回一个「经典+简短」的称呼。"""
    if backend is None:
        return MOCK_ALIGNED.get(std_id, std_id.strip("【】").split("·")[-1].strip())
    import httpx
    api_base, api_key, model = backend
    prompt = PROMPT_TEMPLATE.format(
        std_id=std_id,
        variants="、".join(variants[:15]),
    )
    try:
        r = httpx.post(
            f"{api_base.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": model, "messages": [{"role": "user", "content": prompt}]},
            timeout=60.0 if "localhost" in api_base else 30.0,
        )
        r.raise_for_status()
        content = (r.json().get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
        return content.strip('"\'').split("\n")[0].strip() or MOCK_ALIGNED.get(std_id, std_id)
    except Exception:
        return MOCK_ALIGNED.get(std_id, std_id)


def main() -> None:
    import config
    book_id = getattr(config, "BOOK_ID", "罪与罚")
    mapping = load_mapping()
    books_path = getattr(config, "BOOKS_JSON", ROOT / "data" / "books.json")
    books_path.parent.mkdir(parents=True, exist_ok=True)

    backend = get_llm_backend()
    if backend is not None:
        api_base, _, model = backend
        if "localhost" in api_base or "11434" in api_base:
            print("使用本机 Ollama（免费、免 key）为每个角色选「经典+简短」称呼…\n")
        else:
            print("使用 LLM 为每个角色选一个「经典+简短」称呼…\n")
        result = {}
        for std_id, variants in mapping.items():
            name = ask_llm_for_one_name(std_id, variants, backend)
            result[std_id] = name
            print(f"  {std_id} → {name}")
    else:
        preset = get_preset_for_book(book_id)

        def _fallback(std_id: str) -> str:
            return std_id.strip("【】").split("·")[-1].strip() if "·" in std_id else std_id.strip("【】")

        print("未检测到 Ollama 或 OPENAI_API_KEY，使用内置预设（经典+简短）\n")
        result = {}
        for std_id in mapping:
            result[std_id] = preset.get(std_id, _fallback(std_id))
        for std_id, name in result.items():
            print(f"  {std_id} → {name}")

    # 写回 books.json 中该书的 classic 字段
    books = load_books()
    if book_id not in books:
        books[book_id] = {"mapping": {}, "short": {}, "classic": {}}
    books[book_id]["classic"] = result
    books_path.write_text(json.dumps(books, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已更新: {books_path} 中《{book_id}》的 classic 字段")
    print("重新运行 main.py 即可生成新的 book_clean_classic.txt。")


if __name__ == "__main__":
    main()
