#!/usr/bin/env python3
"""Turn selected verbatim quotes (one per line) into numbered claims.md rows.

Usage: python3 scripts/make_claims.py quotes.txt > rows.md
Escapes | and backslash, keeps inner spacing. Verdict/evidence/date are left
as placeholders that check_claims.py will reject until a human fills them:
this tool never invents a verdict, evidence link, or date.
"""
import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("quotes", type=Path, help="每行一条逐字摘录的文本文件")
    parser.add_argument("--header", action="store_true", help="同时输出五列表头")
    args = parser.parse_args()
    try:
        lines = args.quotes.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError) as exc:
        parser.error(f"无法读取 {args.quotes} ({exc})")
    quotes = [ln.strip() for ln in lines if ln.strip()]
    import unicodedata
    if any(not "".join(c for c in q if unicodedata.category(c) not in ("Cf", "Cc")).strip()
           for q in quotes):
        parser.error("摘录含只有不可见字符的行")
    if not quotes:
        parser.error("摘录文件为空")
    if len(set(quotes)) != len(quotes):
        parser.error("摘录有重复行，请先去重（重复原话会被验收拒绝）")
    if args.header:
        print("| 编号 | 主张原话 | 判定 | 证据链接或缺口 | 核对日期 |")
        print("|---|---|---|---|---|")
    for i, quote in enumerate(quotes, 1):
        cell = quote.replace("\\", "\\\\").replace("|", "\\|")
        print(f"| {i} | {cell} | 待判定 | 待填证据直链或查询缺口 | 待填日期 |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
