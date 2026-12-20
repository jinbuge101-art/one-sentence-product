#!/usr/bin/env python3
"""Align a five-column claims table with a local source, without network access."""
import argparse
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

VERDICTS = ("属实", "注水", "未证", "错误")
HEADERS = (
    ("编号", "#"), ("主张原话", "主张"), ("判定",),
    ("证据链接或缺口", "证据链接"), ("核对日期", "日期"),
)
SOURCE_HEADER = re.compile(
    r"\A作者[：:][ \t]*(?P<author>[^\n]+)\n日期[：:][ \t]*(?P<date>[^\n]+)"
    r"\n来源[：:][ \t]*(?P<url>[^\n]+)\n\n"
)


@dataclass(frozen=True)
class Claim:
    number: str
    quote: str
    verdict: str
    evidence: str
    checked: str


def valid_date(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def valid_url(value):
    """Check a plain HTTP(S) URL's shape only. Never resolve or fetch it."""
    if not isinstance(value, str) or re.search(r'[\s<>"\\|]', value):
        return False
    try:
        url = urlsplit(value)
        host = url.hostname or ""
        return (url.scheme in ("http", "https") and url.username is None
                and url.port != 0 and "." in host and all(
                    re.fullmatch(r"(?!-)[a-zA-Z0-9-]{1,63}(?<!-)", label)
                    for label in host.encode("idna").decode().split(".")
                ))
    except ValueError:
        return False


def cells(line):
    """Only trim cell padding and decode escaped pipe/backslash, never fold text."""
    if not line.startswith("|") or not line.endswith("|"):
        return []
    parts = [""]
    for token in re.split(r"(\\[\\|]|\|)", line[1:-1]):
        if token == "|":
            parts.append("")
        else:
            parts[-1] += token[1:] if token in (r"\\", r"\|") else token
    return [part.strip() for part in parts]


def verify_claims(source, table, minimum=1):
    """Return valid rows and all diagnostics. Source coordinates are one-based."""
    header = SOURCE_HEADER.match(source)
    start = header.end() if header else 0
    lines = [(n, cells(line.strip())) for n, line in enumerate(table.splitlines(), 1)
             if line.strip()]
    if (len(lines) < 2 or len(lines[0][1]) != 5 or len(lines[1][1]) != 5
            or not all(s in options for s, options in zip(lines[0][1], HEADERS))
            or not all(re.fullmatch(r":?-{3,}:?", s) for s in lines[1][1])):
        return [], ["claims.md 需要五列表头和分隔行，请对照 init_product.py 生成的表格"]

    claims, errors = [], []
    seen = set()
    for expected, (line_no, fields) in enumerate(lines[2:], 1):
        label = f"claims.md:{line_no}"
        if len(fields) != 5:
            errors.append(f"{label} 应有 5 列，单元格内的 | 写成 \\|")
            continue
        row = Claim(*fields)
        problems = []
        if row.number != str(expected):
            problems.append(f"编号应为 {expected}（从 1 连续递增）")
        if row.verdict not in VERDICTS:
            problems.append("判定须为 " + "/".join(VERDICTS))
        if not valid_date(row.checked):
            problems.append("核对日期须为有效的 YYYY-MM-DD")
        if row.verdict == "未证":
            gap = re.fullmatch(r"查过[：:](.+?)[；;]缺口[：:](.+)", row.evidence)
            if not gap or not all(s.strip() for s in gap.groups()):
                problems.append("未证须填「查过：来源；缺口：缺失的证据」")
        elif not valid_url(row.evidence):
            problems.append("该行缺少有效的 HTTP(S) 证据直链")
        offset = source.find(row.quote, start)
        if not row.quote or offset < 0:
            problems.append("主张原话为空或未在 original.md 正文逐字命中")
        elif row.quote in seen:
            problems.append("原话重复，请勿重复计数")
        seen.add(row.quote)

        label += f" #{row.number}"
        if problems:
            errors.append(f"{label} " + "，".join(problems))
            continue
        claims.append(row)
        line = source.count("\n", 0, offset) + 1
        column = offset - source.rfind("\n", 0, offset)
        print(f"PASS {label} -> original.md:{line}:{column} {row.verdict}")

    if len(claims) < minimum:
        errors.append(f"有效主张 {len(claims)} 条，要求至少 {minimum} 条")
    counts = Counter(row.verdict for row in claims)
    print(f"有效行 {len(claims)}/{len(lines)-2} " +
          " ".join(f"{v}={counts[v]}" for v in VERDICTS))
    if claims and counts["属实"] == len(claims):
        print("复核提示：全属实，请独立抽查 3 条（不足 3 条则全查）")
    return claims, errors


def read_text(root, name):
    try:
        return (root / name).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"{name} 无法读取 UTF-8 文件 ({type(exc).__name__})") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product", type=Path, help="包含 research/ 的商品目录")
    args = parser.parse_args()
    try:
        _, errors = verify_claims(read_text(args.product, "research/original.md"),
                                  read_text(args.product, "research/claims.md"))
    except ValueError as exc:
        errors = [str(exc)]
    for error in errors:
        print("FAIL", error)
    if not errors:
        print("PASS 摘录与行格式通过，证据内容需另行核实")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
