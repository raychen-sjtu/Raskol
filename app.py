"""
raskol — 陀思妥耶夫斯基 人名统一。运行：streamlit run app.py
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(ROOT))

from modules.mapper import build_variant_to_std
from modules.replacer import replace_entities

st.set_page_config(page_title="Raskol · 陀思妥耶夫斯基人名统一", page_icon="📖", layout="wide")

BOOKS_JSON = ROOT / "data" / "books.json"


def load_all_books() -> dict:
    if not BOOKS_JSON.is_file():
        return {}
    try:
        data = json.loads(BOOKS_JSON.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def list_books() -> list[str]:
    return sorted(load_all_books().keys())


def load_book(book_name: str) -> dict | None:
    return load_all_books().get(book_name)


def clean_text(text: str, book_data: dict, mode: str) -> tuple[str, dict[str, int]]:
    mapping = book_data.get("mapping") or {}
    short = book_data.get("short") or {}
    classic = book_data.get("classic") or {}
    variant_to_std = build_variant_to_std(mapping)
    if not variant_to_std:
        return text, {}
    if mode == "short":
        display_map = {s: short.get(s, s) for s in variant_to_std.values()}
    else:
        display_map = {s: classic.get(s, s) for s in variant_to_std.values()}
    return replace_entities(text, variant_to_std, display_map=display_map)


# ---------- 侧边栏 ----------
st.sidebar.title("Raskol")
st.sidebar.caption("陀思妥耶夫斯基作品人名统一")
books = list_books()
if not books:
    st.sidebar.warning("缺少 data/books.json")
    st.stop()

selected_book = st.sidebar.selectbox("书名", books, key="book")
book_data = load_book(selected_book)
if not book_data:
    st.sidebar.error("无法加载该书")
    st.stop()

mapping = book_data.get("mapping") or {}
mode = st.sidebar.radio("风格", ["short", "classic"], format_func=lambda x: "短称" if x == "short" else "经典名", key="mode")
with st.sidebar.expander("映射"):
    st.json(book_data.get("mapping") or {})

# ---------- 主区 ----------
st.title("Raskol")
st.markdown("把书中同一人物的多种叫法（全名、父称、昵称）统一成一种。左侧选**书名**与**风格**（短称 / 经典名），上传 TXT 后点击净化，即可下载统一人名后的文本。")
st.divider()

uploaded = st.file_uploader("上传 TXT", type=["txt"], key="upload")

if uploaded:
    text = uploaded.getvalue().decode("utf-8", errors="replace")
    st.caption(f"{len(text):,} 字")

    if st.button("净化", type="primary", key="run"):
        if not mapping:
            st.warning("该书暂无变体映射。")
        else:
            t0 = time.perf_counter()
            cleaned, stats = clean_text(text, book_data, mode)
            t1 = time.perf_counter()
            st.success(f"完成 · {sum(stats.values()):,} 处 · {t1 - t0:.1f}s")
            col1, col2 = st.columns(2)
            with col1:
                st.text_area("原文", text[:800], height=280, key="orig")
            with col2:
                st.text_area("净化", cleaned[:800], height=280, key="out")
            st.download_button(
                "下载 TXT",
                data=cleaned,
                file_name=f"{selected_book}_{mode}.txt",
                mime="text/plain",
                key="dl",
            )
