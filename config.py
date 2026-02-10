"""
Lit-Cleaner 配置。书目与名称表统一从 data/books.json 按书读取。
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

# 当前书目（命令行 main/align 用）
BOOK_ID = "罪与罚"

# 单文件多书：书名 -> { mapping, short, classic }
BOOKS_JSON = DATA_DIR / "books.json"

# 输入路径（命令行批量处理用）
INPUT_BOOK = BASE_DIR.parent / "《罪与罚》(jingdianbook-12290).txt"

# 输出模式 -> (说明, 输出文件名)
OUTPUT_MODES = {
    "short": ("短称：罗佳、索尼娅、老太…", "book_clean_short.txt"),
    "classic": ("经典名：拉斯柯尔尼科夫、索菲亚…", "book_clean_classic.txt"),
}

# ---------- LLM（仅 align 用） ----------
USE_MOCK_LLM = True
LLM_API_BASE = os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1")
LLM_API_KEY = os.environ.get("OPENAI_API_KEY", "")
LLM_MODEL = "gpt-4o-mini"
EXTRACT_CHUNK_SIZE = 8000
