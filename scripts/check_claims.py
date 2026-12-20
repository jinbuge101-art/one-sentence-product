#!/usr/bin/env python3
"""Align a five-column claims table with a local source, without network access."""
import argparse
import re
import unicodedata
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


def visible(value):
    """Text a reader can actually see: drop format/control chars (e.g. U+200B)."""
    return "".join(c for c in value if unicodedata.category(c) not in ("Cf", "Cc")).strip()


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


def verify_claims(source, table, minimum=1, as_of=None):
    """Return valid rows and all diagnostics. Source coordinates are one-based."""
    header = SOURCE_HEADER.match(source)
    start = header.end() if header else 0
    pre_errors = []
    head_lines = source.splitlines()[:4]
    looks_like_header = (head_lines and head_lines[0].startswith(("作者：", "作者:"))
                         and any(ln.startswith(("日期：", "日期:", "来源：", "来源:"))
                                 for ln in head_lines[1:]))
    if not header and looks_like_header:
        pre_errors.append("original.md 元数据头损坏：须为作者/日期/来源三行加空行，"
                          "否则作者行会被当正文匹配")
    if header and not valid_date(header["date"]):
        pre_errors.append(f"original.md 日期「{header['date']}」不是有效 YYYY-MM-DD")
    source_date = header["date"] if header and valid_date(header["date"]) else None
    today = as_of or date.today().isoformat()
    lines = [(n, cells(line.strip())) for n, line in enumerate(table.splitlines(), 1)
             if line.strip()]
    if (len(lines) < 2 or len(lines[0][1]) != 5 or len(lines[1][1]) != 5
            or not all(s in options for s, options in zip(lines[0][1], HEADERS))
            or not all(re.fullmatch(r":?-{3,}:?", s) for s in lines[1][1])):
        return [], pre_errors + ["claims.md 需要五列表头和分隔行，请对照 init_product.py 生成的表格"]

    claims, errors = [], list(pre_errors)
    seen = set()
    seen_cores = set()
    spans = []  # (start, end, number, verdict) of matched quotes, for overlap checks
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
        elif row.checked > today:
            problems.append(f"核对日期 {row.checked} 在未来（今天 {today}），核对不可能发生在未来")
        elif source_date and row.checked < source_date:
            problems.append(f"核对日期 {row.checked} 早于原文日期 {source_date}")
        if row.verdict == "未证":
            gap = re.fullmatch(r"查过[：:](.+?)[；;]缺口[：:](.+)", row.evidence)
            trivial = {"无", "没有", "待填", "待查", "未知", "暂无", "-"}
            clean = [visible(s).strip("。．.；;，, ") for s in gap.groups()] if gap else []
            if (not gap or not all(clean) or any(s in trivial for s in clean)):
                problems.append("未证须填「查过：来源；缺口：缺失的证据」，且两段须有可见内容")
        elif not valid_url(row.evidence):
            problems.append("该行缺少有效的 HTTP(S) 证据直链")
        offset = source.find(row.quote, start)
        if not visible(row.quote):
            problems.append("主张原话为空或只有不可见字符")
        elif offset < 0:
            problems.append("主张原话未在 original.md 正文逐字命中")
        elif row.quote in seen:
            problems.append("原话重复，请勿重复计数")
        core = row.quote.rstrip("。．.!！?？；;")
        if core and core in seen_cores and row.quote not in seen:
            problems.append("与已有主张仅差句末标点，同一事实不得重复计数")
        seen.add(row.quote)
        seen_cores.add(core)
        if offset >= 0 and row.quote:
            for s0, e0, n0, v0 in spans:
                overlap = source[max(offset, s0):min(offset + len(row.quote), e0)]
                if (offset < e0 and s0 < offset + len(row.quote) and v0 != row.verdict
                        and re.search(r"[0-9A-Za-z\u4e00-\u9fff]", overlap)):
                    problems.append(
                        f"与 #{n0} 摘录区间重叠但判定相反（{v0} vs {row.verdict}），"
                        "同一处原文不能既属实又错误，请合并或改摘录")
            spans.append((offset, offset + len(row.quote), row.number, row.verdict))

        label += f" #{row.number}"
        if problems:
            errors.append(f"{label} " + "，".join(problems))
            continue
        claims.append(row)
        if not pre_errors:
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
    path = root / name
    if not path.is_file():
        raise ValueError(f"{name} 不存在，请先按 SOP 生成该文件")
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeError:
        raise ValueError(f"{name} 不是有效 UTF-8 文本，请转码后重试") from None
    except OSError as exc:
        raise ValueError(f"{name} 读取失败 ({exc.strerror or type(exc).__name__})") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product", type=Path, help="包含 research/ 的商品目录")
    parser.add_argument("--as-of", metavar="YYYY-MM-DD",
                        help="核对截止日（默认今天；复核历史材料时指定并记入日志）")
    args = parser.parse_args()
    if args.as_of and not valid_date(args.as_of):
        parser.error("--as-of 须为有效 YYYY-MM-DD")
    try:
        _, errors = verify_claims(read_text(args.product, "research/original.md"),
                                  read_text(args.product, "research/claims.md"),
                                  as_of=args.as_of)
    except ValueError as exc:
        errors = [str(exc)]
    for error in errors:
        print("FAIL", error)
    if not errors:
        print("PASS 摘录与行格式通过，证据内容需另行核实")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
