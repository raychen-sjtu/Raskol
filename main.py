"""
Lit-Cleaner 命令行入口。
从 data/books.json 按 BOOK_ID 取映射 → 加载原文 → 按 short/classic 各输出一个 txt。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import config
from modules.mapper import build_variant_to_std
from modules.replacer import print_replacement_summary, replace_entities

try:
    from rich.console import Console
    from rich.table import Table
    RICH = True
except ImportError:
    RICH = False


def load_books() -> dict:
    """data/books.json"""
    path = getattr(config, "BOOKS_JSON", ROOT / "data" / "books.json")
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def load_book_text(path: Path) -> str:
    """加载书籍原文，兼容 UTF-8 等编码错误。"""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"书籍文件不存在: {path}")
    for enc in ("utf-8", "utf-8-sig", "gbk", "gb2312", "cp936"):
        try:
            return path.read_text(encoding=enc, errors="replace")
        except (UnicodeDecodeError, LookupError):
            continue
    return path.read_bytes().decode("utf-8", errors="replace")


def _display_map_from_dict(
    variant_to_std: dict[str, str],
    name_dict: dict[str, str],
) -> dict[str, str]:
    """用 name_dict（标准ID -> 展示名）生成 display_map，缺项用标签里·后的部分或【】内内容。"""
    display_map = {}
    for std_id in dict.fromkeys(variant_to_std.values()):
        if std_id in name_dict:
            display_map[std_id] = name_dict[std_id]
        elif "·" in std_id:
            display_map[std_id] = std_id.split("·")[-1].strip()
        else:
            display_map[std_id] = std_id.strip("【】")
    return display_map


def main() -> None:
    console = Console() if RICH else None

    book_id = getattr(config, "BOOK_ID", "罪与罚")
    if RICH:
        console.print(f"[bold blue]Lit-Cleaner[/] — 《{book_id}》实体统一 · 两种模式各出一份 txt", justify="center")
        console.print()

    books = load_books()
    book_data = books.get(book_id) if books else None
    if not book_data:
        msg = f"错误：books.json 中未找到《{book_id}》或 data/books.json 不存在"
        if RICH:
            console.print(f"[red]{msg}[/]")
        else:
            print(msg)
        sys.exit(1)

    mapping = book_data.get("mapping") or {}
    short_names = book_data.get("short") or {}
    classic_names = book_data.get("classic") or {}

    input_path = config.INPUT_BOOK
    if not input_path.exists():
        msg = f"错误：找不到输入文件 {input_path}"
        if RICH:
            console.print(f"[red]{msg}[/]")
        else:
            print(msg)
        sys.exit(1)

    if RICH:
        with console.status("[bold green]正在加载书籍...", spinner="dots"):
            text = load_book_text(input_path)
        console.print(f"[green]已加载[/] {len(text):,} 字 — {input_path.name}\n")
    else:
        text = load_book_text(input_path)
        print(f"已加载 {len(text):,} 字 — {input_path.name}\n")

    if RICH and mapping:
        console.print(f"[green]已加载实体映射[/] 共 {len(mapping)} 个标准实体\n")

    variant_to_std = build_variant_to_std(mapping)
    data_dir = getattr(config, "DATA_DIR", config.BASE_DIR / "data")
    data_dir.mkdir(parents=True, exist_ok=True)
    modes = getattr(config, "OUTPUT_MODES", {
        "short": ("短称 罗佳、索尼娅…", "book_clean_short.txt"),
        "classic": ("经典名 拉斯柯尔尼科夫、索菲亚…", "book_clean_classic.txt"),
    })

    results: list[tuple[str, str, dict[str, int], str]] = []

    for mode_key, (desc, filename) in modes.items():
        if mode_key == "short":
            display_map = _display_map_from_dict(variant_to_std, short_names) if short_names else {s: s.split("·")[-1].strip() for s in variant_to_std.values()}
            result, stats = replace_entities(
                text,
                variant_to_std,
                format_tpl=None,
                display_map=display_map,
            )
        else:  # classic
            display_map = _display_map_from_dict(variant_to_std, classic_names) if classic_names else {s: s.split("·")[-1].strip() for s in variant_to_std.values()}
            result, stats = replace_entities(
                text,
                variant_to_std,
                format_tpl=None,
                display_map=display_map,
            )
        out_path = data_dir / filename
        out_path.write_text(result, encoding="utf-8")
        results.append((mode_key, desc, stats, str(out_path)))

    # 打印模式说明与输出路径
    if RICH:
        table = Table(title="两种模式 · 各生成一个 txt")
        table.add_column("模式", style="cyan")
        table.add_column("效果说明", style="white")
        table.add_column("输出文件", style="green")
        table.add_column("字数", justify="right", style="dim")
        for mode_key, desc, stats, out_path in results:
            path = Path(out_path)
            n_chars = len(path.read_text(encoding="utf-8"))
            table.add_row(mode_key, desc, path.name, f"{n_chars:,}")
        console.print(table)
        console.print()
        for mode_key, desc, stats, out_path in results:
            console.print(f"  [bold]{mode_key}[/] → [green]{out_path}[/]")
    else:
        print("两种模式 · 各生成一个 txt")
        print("-" * 60)
        for mode_key, desc, stats, out_path in results:
            n_chars = len(Path(out_path).read_text(encoding="utf-8"))
            print(f"  {mode_key}: {desc}")
            print(f"    → {out_path}  ({n_chars:,} 字)")
        print("-" * 60)

    # 统计表（以第一次的 stats 为代表，三次替换次数一致）
    if results:
        _, _, stats, _ = results[0]
        if RICH and stats:
            t2 = Table(title="实体替换统计")
            t2.add_column("标准ID", style="cyan")
            t2.add_column("替换次数", justify="right", style="green")
            for std_id, count in sorted(stats.items(), key=lambda x: -x[1]):
                t2.add_row(std_id, str(count))
            t2.add_row("合计", str(sum(stats.values())), style="bold")
            console.print(t2)
        else:
            print_replacement_summary(stats)


if __name__ == "__main__":
    main()
