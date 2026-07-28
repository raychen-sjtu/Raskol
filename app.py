"""Raskol — ready-to-read Chinese Dostoevsky editions and a secondary TXT tool."""
from __future__ import annotations

import json
import time
from pathlib import Path

import streamlit as st

from modules.catalog import canonicalize, get_book, load_catalog, load_manifest
from modules.mapper import build_variant_to_std
from modules.replacer import replace_entities

ROOT = Path(__file__).resolve().parent
LEGACY_PATH = ROOT / "data" / "books.json"

st.set_page_config(
    page_title="Raskol · 俄国小说人名减负计划",
    page_icon="Р",
    layout="wide",
)

st.markdown(
    """
    <style>
    :root {
      --paper: #f4f0e8;
      --ink: #1d1c1a;
      --muted: #6f6a61;
      --red: #8f2f2a;
      --line: #d8d0c3;
    }
    .stApp { background: var(--paper); color: var(--ink); }
    .block-container { max-width: 1120px; padding-top: 3rem; padding-bottom: 5rem; }
    h1, h2, h3 { font-family: Georgia, "Noto Serif SC", serif; letter-spacing: -.02em; }
    .raskol-kicker {
      color: var(--red); font-size: .78rem; font-weight: 750;
      letter-spacing: .18em; text-transform: uppercase; margin-bottom: .8rem;
    }
    .raskol-hero {
      border-top: 1px solid var(--ink); border-bottom: 1px solid var(--line);
      padding: 2rem 0 2.2rem; margin-bottom: 1.5rem;
    }
    .raskol-hero h1 {
      font-size: clamp(3.2rem, 7vw, 6.5rem); line-height: .9;
      margin: 0 0 1.2rem; font-weight: 500;
    }
    .raskol-hero p { max-width: 680px; color: var(--muted); font-size: 1.08rem; line-height: 1.75; }
    .book-card {
      border: 1px solid var(--line); border-radius: 4px; padding: 1.4rem 1.5rem;
      background: rgba(255,255,255,.28); min-height: 190px;
    }
    .book-card .year { color: var(--red); font-size: .8rem; letter-spacing: .12em; }
    .book-card h2 { margin: .35rem 0 .2rem; }
    .book-card .en { color: var(--muted); font-family: Georgia, serif; font-style: italic; }
    .book-card p { line-height: 1.7; }
    [data-testid="stMetric"] {
      background: rgba(255,255,255,.22); border-top: 2px solid var(--ink); padding: 1rem;
    }
    [data-baseweb="tab-list"] { gap: 1.5rem; border-bottom: 1px solid var(--line); }
    [data-baseweb="tab"] { padding-left: 0; padding-right: 0; }
    .small-note { color: var(--muted); font-size: .86rem; line-height: 1.65; }
    div.stDownloadButton > button, div.stButton > button {
      border-radius: 2px; min-height: 3rem; font-weight: 700;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def catalog_data() -> dict:
    return load_catalog()


def manifest_data() -> dict:
    return load_manifest()


def legacy_data() -> dict:
    if not LEGACY_PATH.exists():
        return {}
    return json.loads(LEGACY_PATH.read_text(encoding="utf-8"))


def decode_upload(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "big5"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", errors="replace")


def clean_legacy(text: str, book: dict, mode: str) -> tuple[str, dict[str, int]]:
    variant_map = build_variant_to_std(book.get("mapping", {}), strict=True)
    display = book.get(mode, {})
    return replace_entities(text, variant_map, display_map=display)


catalog = catalog_data()
manifest = manifest_data()
manifest_by_slug = {book["slug"]: book for book in manifest.get("books", [])}

st.markdown(
    """
    <div class="raskol-kicker">Raskol / 中文阅读版</div>
    <div class="raskol-hero">
      <h1>名字简单一点，<br>陀氏仍然复杂。</h1>
      <p>把全名、父称、昵称和旧式转写统一成一个稳定称呼。先提供五本已经处理好的 TXT；
      上传工具留在后面，给你自己的版本使用。</p>
    </div>
    """,
    unsafe_allow_html=True,
)

metrics = st.columns(3)
total_mentions = sum(item.get("name_mentions", 0) for item in manifest_by_slug.values())
total_entities = sum(len(book["entities"]) for book in catalog["books"])
metrics[0].metric("成品文本", f"{len(manifest_by_slug)}/5 本")
metrics[1].metric("统一人物", f"{total_entities} 位")
metrics[2].metric("处理人名", f"{total_mentions:,} 处")

library_tab, tool_tab, method_tab = st.tabs(["成品书库", "处理自己的 TXT", "方法与来源"])

with library_tab:
    st.write("")
    bundle_info = manifest.get("bundle") or {}
    bundle_path = ROOT / bundle_info.get("output", "")
    if bundle_info and bundle_path.exists():
        st.download_button(
            "一次下载五本中文 TXT（ZIP）",
            data=bundle_path.read_bytes(),
            file_name="Raskol-陀思妥耶夫斯基中文阅读版-五本.zip",
            mime="application/zip",
            type="primary",
            width="stretch",
        )
        st.caption("解压后约 6.5 MB，压缩包内五本均已完成人名统一。")
        st.divider()
    selected_slug = st.selectbox(
        "选择一本",
        [book["slug"] for book in catalog["books"]],
        format_func=lambda slug: f"《{get_book(slug, catalog)['title_zh']}》",
        label_visibility="collapsed",
    )
    book = get_book(selected_slug, catalog)
    build = manifest_by_slug.get(selected_slug, {})
    left, right = st.columns([1.55, 1], gap="large")

    with left:
        st.markdown(
            f"""
            <div class="book-card">
              <div class="year">{book['year']} · READER EDITION</div>
              <h2>《{book['title_zh']}》</h2>
              <div class="en">{book['title']}</div>
              <p>{book['summary_zh']}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        output_path = ROOT / book["output"]
        if output_path.exists():
            st.download_button(
                f"下载《{book['title_zh']}》中文 TXT",
                data=output_path.read_bytes(),
                file_name=f"{book['title_zh']}-Raskol阅读版.txt",
                mime="text/plain; charset=utf-8",
                type="primary",
                width="stretch",
            )
        else:
            st.warning("成品尚未生成。运行 `python scripts/build_library.py`。")

    with right:
        st.caption("这一版做了什么")
        st.metric("处理的人名出现", f"{build.get('name_mentions', 0):,} 处")
        st.metric("统一的主要人物", f"{len(book['entities'])} 位")
        st.markdown(
            f"""
            <div class="small-note">
            译者：{book['source']['translator']}<br>
            底本：{book['source']['edition_title']}（简体中文）<br>
            正文：不改写情节与句子，只处理人物称呼
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.link_button("查看原始版本", book["source"]["url"], width="stretch")

    with st.expander("查看统一规则"):
        rows = [
            {
                "统一称呼": entity["canonical"],
                "人物全名": entity["full_name"],
                "底本及常见变体": " / ".join(
                    [*entity["aliases"], *entity.get("variants_other_editions", [])][:6]
                )
                or "原文已统一",
            }
            for entity in book["entities"]
        ]
        st.dataframe(rows, hide_index=True, width="stretch")

    output_path = ROOT / book["output"]
    if output_path.exists():
        with st.expander("阅读开头预览"):
            preview = output_path.read_text(encoding="utf-8")[:7000]
            st.text_area("preview", preview, height=420, label_visibility="collapsed")

with tool_tab:
    st.subheader("自己的版本，也可以拖进来")
    st.caption("五本成品的映射已经按这套中文译名校验；旧版十本映射继续兼容。")
    source_kind = st.radio(
        "映射数据",
        ["五本中文成品映射", "旧版十本中文映射"],
        horizontal=True,
    )
    if source_kind == "五本中文成品映射":
        tool_options = {f"《{book['title_zh']}》 · 中文": book for book in catalog["books"]}
        mode = "canonical"
    else:
        legacy = legacy_data()
        tool_options = {f"《{name}》 · 中文": data for name, data in legacy.items()}
        mode = st.radio("统一风格", ["classic", "short"], format_func={"classic": "经典名", "short": "短称"}.get, horizontal=True)

    selected_label = st.selectbox("书目", list(tool_options))
    uploaded = st.file_uploader("上传 TXT", type=["txt"])
    if uploaded:
        text = decode_upload(uploaded.getvalue())
        st.caption(f"{len(text):,} 字符 · {uploaded.name}")
        run_key = f"{source_kind}:{selected_label}:{mode}:{uploaded.name}:{len(text)}"
        if st.button("开始统一人名", type="primary"):
            started = time.perf_counter()
            if source_kind == "五本中文成品映射":
                cleaned, stats = canonicalize(text, tool_options[selected_label])
            else:
                cleaned, stats = clean_legacy(text, tool_options[selected_label], mode)
            st.session_state["clean_result"] = {
                "key": run_key,
                "text": cleaned,
                "stats": stats,
                "seconds": time.perf_counter() - started,
            }
        result = st.session_state.get("clean_result")
        if result and result["key"] == run_key:
            st.success(
                f"完成：处理 {sum(result['stats'].values()):,} 处人名，"
                f"耗时 {result['seconds']:.2f} 秒。"
            )
            before, after = st.columns(2)
            before.text_area("原文", text[:5000], height=320)
            after.text_area("处理后", result["text"][:5000], height=320)
            st.download_button(
                "下载处理结果",
                data=result["text"].encode("utf-8"),
                file_name=f"{Path(uploaded.name).stem}-raskol.txt",
                mime="text/plain; charset=utf-8",
                width="stretch",
            )

with method_tab:
    st.subheader("这不是翻译，也不是摘要")
    st.write(
        "Raskol 只把同一人物在原文里的全名、父称、昵称和旧式拼写映射到一个稳定称呼。"
        "替换采用最长优先、单次扫描，并为拉丁姓名增加词边界，避免把 `Ivan` 错换进 "
        "`Ivanovitch`。含义、段落与叙事顺序不做改写。"
    )
    st.subheader("五本书为什么用这一版")
    st.write(
        "五本成品都从同一套上海译文中文九卷合集拆分：《罪与罚》由岳麟翻译，"
        "《白痴》和《卡拉马佐夫兄弟》由荣如德翻译，《鬼》（通称《群魔》）和"
        "《死屋手记》由娄自良翻译。每本 TXT 顶部保留底本、译者和 ISBN。"
    )
    st.info(
        "映射数据在 `data/library.json`；拆书与构建脚本都保留在 `scripts/`，"
        "方便逐条核对和重新生成。"
    )
