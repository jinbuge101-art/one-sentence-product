#!/usr/bin/env python3
"""Read-only, offline acceptance checks. Exit 0 on pass, 1 on failure, 2 on CLI misuse."""
import argparse
import json
import re
from collections import Counter
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path

from check_claims import (
    SOURCE_HEADER, VERDICTS, read_text, valid_date, valid_url, verify_claims,
)
from init_product import COMPLIANCE, REPLIES, SECTIONS


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"spec.json 重复字段 {key}")
        result[key] = value
    return result


def filled(value):
    return isinstance(value, str) and bool(value.strip())


def check_spec(root):
    try:
        spec = json.loads(read_text(root, "spec.json"), object_pairs_hook=unique_keys,
                          parse_float=Decimal)
    except json.JSONDecodeError as exc:
        raise ValueError(f"spec.json 解析失败 ({exc})") from exc
    if not isinstance(spec, dict):
        raise ValueError("spec.json 顶层须为对象")
    errors = []
    if not valid_url(spec.get("source_url")):
        errors.append("source_url 须为原文 HTTP(S) 直链")
    for key in ("audience", "selling_point"):
        if not filled(spec.get(key)):
            errors.append(f"{key} 须为非空文本")
    price = spec.get("price_cny")
    if (type(price) not in (int, Decimal) or price <= 0
            or not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", str(price))):
        errors.append("price_cny 须为正数，最多两位小数")
    minimum = spec.get("min_claims")
    if type(minimum) is not int or minimum < 10:
        errors.append("min_claims 须为至少 10 的整数")
    for key in ("required_sections", "banned_phrases"):
        items = spec.get(key)
        if (not isinstance(items, list) or not all(filled(s) and s.strip() == s for s in items)
                or len(set(items)) != len(items)):
            errors.append(f"{key} 须为无重复的非空字符串列表，可用 [] 表示无附加禁词")
        elif key == "required_sections":
            missing = [s for s in SECTIONS if s not in items]
            if missing or any(re.search(r"\s", s) for s in items):
                errors.append(f"required_sections 不能含空白，缺少必备锚点 {missing}")
    if errors:
        raise ValueError("spec.json " + "，".join(errors))
    return spec


def check_research(root, spec):
    source = read_text(root, "research/original.md")
    table = read_text(root, "research/claims.md")
    claims, errors = verify_claims(source, table, spec["min_claims"])
    header = SOURCE_HEADER.match(source)
    if (not header or not filled(header["author"]) or not valid_date(header["date"])
            or header["url"] != spec["source_url"]):
        errors.append("original.md 应以作者、日期、来源三行及空行开头，来源须与 spec 一致")
    if len(source.encode()) <= 2000:
        errors.append("original.md 须超过 2000 字节")
    if errors:
        return claims, errors
    draft = read_text(root, "research/report-draft.md")
    for word in ("结论", "核验", "利益", "清单", "未闭合"):
        if not re.search(r"^#{1,6}[ \t]+[^\n]*" + word, draft, re.M):
            errors.append(f"report-draft.md 缺少标题「{word}」")
    summary = re.findall(r"^- #([0-9]+)[ \t]+([^\s，。、,：:]+)", draft, re.M)
    if not errors and summary != [(c.number, c.verdict) for c in claims]:
        errors.append("report-draft.md 逐行写「- #编号 判定，说明」，与 claims.md 顺序和判定一致")
    return claims, errors


def check_wording(name, text, extra=()):
    blocked = ["免费送", "保证", "稳赚", "包赚", "一定赚", *extra]
    return [f"{name} 命中禁词「{word}」" for word in blocked if word in text]


class Report(HTMLParser):
    """Extract the SOP's section, row and visible cover markers, without running JS."""

    def __init__(self):
        super().__init__()
        self.sections = {}
        self.section = self.row = self.count = self.skip = None
        self.rows = {}
        self.counts = {}
        self.templates = Counter()
        self.text = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("style", "script"):
            self.skip = tag
        for key in ("src", "srcset", "poster", "data", "href", "xlink:href"):
            value = (attrs.get(key) or "").strip()
            if key == "href" and tag == "a":
                continue
            if value and not value.lower().startswith(("data:", "#")):
                self.errors.append(f"外部资源 <{tag} {key}>")
        if tag == "section":
            key = attrs.get("id")
            if not key or key in self.sections or self.section is not None:
                self.errors.append("section 必须有唯一 id 且不可嵌套")
            self.section = key
            self.sections[key] = []
        if tag == "td" and self.section == "核验" and self.row is None:
            self.errors.append("核验区的数据单元格必须在带编号的 tr 内")
        if "data-claim-id" in attrs:
            key = attrs["data-claim-id"]
            if tag != "tr" or self.section != "核验" or not key or key in self.rows:
                self.errors.append(f"核验行位置或编号异常 #{key}")
            self.row = key
            self.rows[key] = (attrs.get("data-verdict"), [], [])
        if self.row is not None and tag == "a":
            self.rows[self.row][2].append(attrs.get("href"))
        if "data-count" in attrs:
            key = attrs["data-count"]
            if (tag != "span" or self.section != "cover" or key not in VERDICTS
                    or key in self.counts):
                self.errors.append(f"封面计数位置或重复字段 {key}")
            self.count = key
            self.counts[key] = []
        if self.section == "模板" and tag == "table":
            self.templates[attrs.get("data-template")] += 1

    def handle_endtag(self, tag):
        if tag == self.skip:
            self.skip = None
        if tag == "section":
            self.section = None
        if tag == "tr":
            self.row = None
        if tag == "span":
            self.count = None

    def handle_data(self, data):
        if self.skip:
            return
        self.text.append(data)
        if self.section is not None:
            self.sections[self.section].append(data)
        if self.row is not None:
            self.rows[self.row][1].append(data)
        if self.count is not None:
            self.counts[self.count].append(data)


def check_build(root, spec, claims):
    html = read_text(root, "build/index.html")
    report = Report()
    try:
        report.feed(html)
        report.close()
    except (ValueError, AssertionError) as exc:
        raise ValueError("build/index.html 解析失败，请检查 HTML 标记") from exc
    # A claim may have to be quoted verbatim even when it is banned in advertising.
    errors = report.errors + check_wording("index.html", "".join(report.text))
    if len(html.encode()) <= 10000:
        errors.append("index.html 须超过 10000 字节")
    if re.search(r"""@import\b|url\(\s*['"]?(?!['"\s]|data:|#)""", html, re.I):
        errors.append("外部 CSS 资源")
    for name in spec["required_sections"]:
        if not "".join(report.sections.get(name, [])).strip():
            errors.append(f"缺少非空 section #{name}")
    if not report.templates["blank"] or report.templates["blank"] != report.templates["example"]:
        errors.append("模板区须有等量的空白表和算例表")
    if set(report.rows) != {c.number for c in claims}:
        errors.append("核验表 ID 集与 claims.md 不一致")
    for c in claims:
        if c.number not in report.rows:
            continue
        verdict, chunks, links = report.rows[c.number]
        text = "".join(chunks)
        if verdict != c.verdict or c.verdict not in text or c.quote not in text:
            errors.append(f"核验行 #{c.number} 原话或判定不一致")
        if c.verdict == "未证":
            if c.evidence not in text or c.checked not in text:
                errors.append(f"核验行 #{c.number} 缺查询记录或核对日期")
        elif c.evidence not in links:
            errors.append(f"核验行 #{c.number} 缺对应证据直链")
    counts = Counter(c.verdict for c in claims)
    for verdict in VERDICTS:
        shown = "".join(report.counts.get(verdict, [])).strip()
        if shown != str(counts[verdict]):
            errors.append(f"封面 {verdict} 应为 {counts[verdict]}，实际 {shown!r}")
    return errors


def check_listing(root, spec):
    listing = read_text(root, "listing/listing.md")
    replies = read_text(root, "listing/replies.md")
    compliance = read_text(root, "listing/compliance.md")
    errors = check_wording("listing.md", listing, spec["banned_phrases"])
    errors.extend(check_wording("replies.md", replies, spec["banned_phrases"]))
    prices = re.findall(r"^价格[：:](.*)$", listing, re.M)
    price = re.fullmatch(r"[¥￥]?([0-9]+(?:\.[0-9]{1,2})?)", prices[0].strip()) if len(prices) == 1 else None
    if not price or Decimal(price[1]) != spec["price_cny"]:
        errors.append("listing.md 价格行缺失、重复或与 price_cny 不一致")
    for key in ("标题", "描述"):
        if not re.search(rf"^{key}[：:][ \t]*\S", listing, re.M):
            errors.append(f"listing.md 缺少{key}")
    if "不构成投资建议" not in listing:
        errors.append("listing.md 缺少「不构成投资建议」")
    answers = set()
    for key in REPLIES:
        lines = re.findall(rf"^{key}[：:](.*)$", replies, re.M)
        if len(lines) != 1 or not lines[0].strip() or lines[0].strip() in answers:
            errors.append(f"replies.md「{key}」缺失、空白或重复")
        else:
            answers.add(lines[0].strip())
    for i, item in enumerate(COMPLIANCE, 1):
        lines = re.findall(rf"^- \[.\] C{i}\b.*$", compliance, re.M)
        if len(lines) != 1 or not re.fullmatch(rf"- \[x\] C{i} {re.escape(item)}｜依据：\s*\S.*", lines[0]):
            errors.append(f"compliance.md C{i} 须保留原项、勾选一次并填写依据")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product", type=Path)
    parser.add_argument("--stage", choices=("spec", "research", "build", "listing", "all"), default="all")
    args = parser.parse_args()
    root, stage = args.product, args.stage
    errors = []
    try:
        spec = check_spec(root)
        print("PASS spec.json")
        if stage in ("research", "build", "all"):
            claims, problems = check_research(root, spec)
            errors.extend(problems)
            if not problems and stage in ("build", "all"):
                errors.extend(check_build(root, spec, claims))
        if stage in ("listing", "all"):
            errors.extend(check_listing(root, spec))
    except ValueError as exc:
        errors.append(str(exc))
    for error in errors:
        print("FAIL", error)
    print("FAILURES ABOVE" if errors else f"ALL PASS ({stage})")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
