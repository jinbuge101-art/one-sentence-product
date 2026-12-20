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
    SOURCE_HEADER, VERDICTS, read_text, valid_date, valid_url, verify_claims, visible,
)
from init_product import COMPLIANCE, REPLIES, SECTIONS, TOPIC_FIELDS


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"spec.json 重复字段 {key}")
        result[key] = value
    return result


def filled(value):
    return isinstance(value, str) and bool(visible(value))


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
        if not filled(spec.get(key)) or visible(spec[key]) in ("待填", "待定", "无", "未知"):
            errors.append(f"{key} 须为非空文本（不可见字符与占位词不算）")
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


def check_topic(root):
    """Topic gate: five 0-2 scores, total >= 6, >= 10 natural claims. Unknowns named."""
    text = read_text(root, "research/topic-score.md")
    errors, total = [], 0
    for field in TOPIC_FIELDS:
        found = re.findall(rf"^{field}[：:](.*)$", text, re.M)
        if len(found) != 1 or not re.fullmatch(r"[ \t]*[0-2][ \t]*", found[0] if found else ""):
            errors.append(f"topic-score.md「{field}」须恰有一行 0/1/2 分")
        else:
            total += int(found[0])
    for field in ("依据", "未知项"):
        found = re.findall(rf"^{field}[：:](.*)$", text, re.M)
        value = visible(found[0]) if len(found) == 1 else ""
        if len(found) != 1 or len(value) < 6 or value in ("无", "待填", "无依据"):
            errors.append(f"topic-score.md「{field}」须写明检索范围/抓取时点或未知项"
                          "（无数据按低分计，不能只写「无」）")
    found = re.findall(r"^自然可核验主张[：:](.*)$", text, re.M)
    if (len(found) != 1 or not re.fullmatch(r"[ \t]*[0-9]+[ \t]*", found[0] if found else "")
            or int(found[0]) < 10):
        errors.append("topic-score.md「自然可核验主张」须恰有一行至少 10 的整数，少于 10 条停机不拆凑")
    if not errors and total < 6:
        errors.append(f"选题总分 {total}/10 低于 6 分门槛，停机换题")
    return errors


def check_draft(root, claims):
    draft = read_text(root, "research/report-draft.md")
    errors = []
    heads = [(m.start(), m.end(), m.group(1)) for m in
             re.finditer(r"^#{2,6}[ \t]+([^\n]*)$", draft, re.M)]
    sections = {}
    for i, (pos, endpos, title) in enumerate(heads):
        end = heads[i + 1][0] if i + 1 < len(heads) else len(draft)
        body = draft[endpos:end]
        words = [w for w in ("结论", "核验", "利益", "清单", "未闭合") if w in title]
        if len(words) > 1:
            errors.append(f"report-draft.md 标题「{title}」合并了多节，五节须分开写")
        for word in words:
            if word in sections:
                errors.append(f"report-draft.md「{word}」节重复")
            sections.setdefault(word, body)
    for word in ("结论", "核验", "利益", "清单", "未闭合"):
        if word not in sections:
            errors.append(f"report-draft.md 缺少独立标题节「{word}」（五节须分开写，一级标题不算）")
        elif not visible(sections[word]):
            errors.append(f"report-draft.md「{word}」节为空")
    if errors:
        return errors
    rows = re.findall(r"^- #([0-9]+)[ \t]+([^\s，。、,：:]+)[，。、,：:][ \t]*(\S.*)$",
                      sections["核验"], re.M)
    bad = [ln for ln in sections["核验"].splitlines()
           if ln.startswith("- #") and not re.match(
               r"^- #[0-9]+[ \t]+[^\s，。、,：:]+[，。、,：:][ \t]*\S", ln)]
    if bad:
        errors.append(f"report-draft.md 核验节有格式不全的行：{bad[0][:40]}")
    for number, verdict, note in rows:
        if not visible(note) or visible(note) in ("待填", "无", "同上"):
            errors.append(f"report-draft.md 核验节 #{number} 说明为空或占位")
    got = [(n, v) for n, v, _ in rows]
    want = [(c.number, c.verdict) for c in claims]
    if got != want:
        for i, (g, w) in enumerate(zip(got, want)):
            if g != w:
                errors.append(f"report-draft.md 核验节第 {i + 1} 行 #{g[0]} 判定为「{g[1]}」，"
                              f"claims.md 为 #{w[0]}「{w[1]}」，须一致")
                break
        else:
            errors.append(f"report-draft.md 核验节应有 {len(want)} 行「- #编号 判定，说明」，"
                          f"实际 {len(got)} 行（判定后须有说明，行须在核验节内）")
    return errors


def check_research(root, spec):
    errors = []
    try:
        errors.extend(check_topic(root))
    except ValueError as exc:
        errors.append(str(exc))
    source = read_text(root, "research/original.md")
    table = read_text(root, "research/claims.md")
    claims, problems = verify_claims(source, table, spec["min_claims"])
    errors.extend(problems)
    header = SOURCE_HEADER.match(source)
    if (not header or not filled(header["author"]) or not valid_date(header["date"])
            or header["url"] != spec["source_url"]):
        errors.append("original.md 应以作者、日期、来源三行及空行开头，来源须与 spec 一致")
    if len(source.encode()) <= 2000:
        errors.append("original.md 须超过 2000 字节")
    if problems:
        return claims, errors
    try:
        errors.extend(check_draft(root, claims))
    except ValueError as exc:
        errors.append(str(exc))
    return claims, errors


def check_wording(name, text, extra=()):
    blocked = ["免费送", "保证", "稳赚", "包赚", "一定赚", *extra]
    cleaned = text
    for negated in ("不保证", "不承诺", "无法保证", "不能保证"):
        cleaned = cleaned.replace(negated, "")
    return [f"{name} 命中禁词「{word}」" for word in blocked if word in cleaned]


RESOURCE_ATTRS = ("src", "poster", "data", "background", "ping", "manifest",
                  "xlink:href", "formaction", "action")
CSS_EXTERNAL = re.compile(
    r"@import\b|url\(\s*['\"]?(?!['\"\s]|data:|#)|image-set\(\s*['\"]?https?:", re.I)


def srcset_urls(value):
    # Drop data-URI candidates first: their payload contains commas.
    rest = re.sub(r"data:[^\s]+(?:\s+\d+(?:\.\d+)?[wx])?", " ", value or "")
    return [cand.strip().split()[0] for cand in rest.split(",") if cand.strip()]


def css_external(css):
    css = re.sub(r"/\*.*?\*/", " ", css or "", flags=re.S)
    if re.search(r"@import\b", css, re.I):
        return True
    if re.search(r"url\(\s*['\"]?(?!['\"\s]|data:|#)", css, re.I):
        return True
    for m in re.finditer(r"image-set\((.*?)\)", css, re.I | re.S):
        inner = re.sub(r"data:[^\s'\"]+", " ", m.group(1))
        if re.search(r"https?:|//|url\(", inner, re.I):
            return True
    return False


class Report(HTMLParser):
    """Extract section/row/count markers from visible content, without running JS."""

    def __init__(self):
        super().__init__()
        self.sections = {}
        self.section = self.row = self.count = None
        self.rows = {}
        self.counts = {}
        self.count_labels = {}
        self.templates = []  # (kind, rows, cols, nonempty_cells, empty_cells)
        self._table = None
        self.text = []
        self.errors = []
        self._skip = []  # stack of (tag, reason): style/script/hidden subtrees
        self._cell = None
        self._link = None
        self.header_cells = []  # th texts inside 核验 section
        self.cover_text = []
        self._tags = []  # open-tag stack for unclosed-tag check
        self._cover_tail = ""

    def _hidden(self, attrs):
        style = re.sub(r"\s+", "", (attrs.get("style") or "").lower())
        return ("hidden" in attrs or attrs.get("aria-hidden") == "true"
                or "display:none" in style or "visibility:hidden" in style)

    VOID = {"br", "img", "hr", "meta", "link", "input", "col", "wbr",
            "area", "base", "embed", "source", "track"}

    def handle_startendtag(self, tag, attrs_list):
        # Self-closing syntax still loads resources: check attributes.
        self._resources(tag, dict(attrs_list))

    def _resources(self, tag, attrs):
        for key in RESOURCE_ATTRS:
            value = (attrs.get(key) or "").strip()
            if value and not value.lower().startswith(("data:", "#", "mailto:")):
                self.errors.append(f"外部资源 <{tag} {key}>")
        href = (attrs.get("href") or "").strip()
        if tag != "a" and href and not href.lower().startswith(("data:", "#")):
            self.errors.append(f"外部资源 <{tag} href>")
        for url in srcset_urls(attrs.get("srcset") or ""):
            if not url.lower().startswith(("data:", "#")):
                self.errors.append(f"外部资源 <{tag} srcset> {url[:60]}")
        if attrs.get("style") and css_external(attrs["style"]):
            self.errors.append(f"外部 CSS 资源 <{tag} style>")
        if tag == "iframe":
            srcdoc = attrs.get("srcdoc") or ""
            if re.search(r"(?:src|href)\s*=\s*['\"]?(?!data:|#)[^'\"\s>]+", srcdoc, re.I):
                self.errors.append("外部资源 <iframe srcdoc> 内嵌资源")

    def handle_starttag(self, tag, attrs_list):
        if tag not in self.VOID:
            self._tags.append(tag)
        attrs = dict(attrs_list)
        if self._skip and self._skip[-1][1] in ("style", "script"):
            if tag not in self.VOID:
                self._skip.append((tag, self._skip[-1][1]))
            return
        self._resources(tag, attrs)
        if self._skip:  # hidden/template subtree: resources checked, content inert
            if tag not in self.VOID:
                self._skip.append((tag, self._skip[-1][1]))
            return
        if tag in ("style", "script"):
            self._skip.append((tag, tag))
            if tag == "style":
                self._style_text = []
            return
        if tag == "template" or self._hidden(attrs):
            if tag not in self.VOID:
                self._skip.append((tag, "hidden"))
            return
        if tag == "section":
            key = attrs.get("id")
            if not key or key in self.sections or self.section is not None:
                self.errors.append("section 必须有唯一 id 且不可嵌套")
            self.section = key
            self.sections[key] = []
        if tag == "table" and self.section == "模板" and "data-template" in attrs:
            self._table = [attrs.get("data-template"), 0, 0, 0, 0, None, []]
        if self._table is not None and tag == "tr":
            self._table[1] += 1
            self._table[5] = 0
            self._table[6].append([])
        if tag in ("td", "th"):
            if self.section == "核验" and self.row is None and tag == "td":
                self.errors.append("核验区的数据单元格必须在带编号的 tr 内")
            self._cell = []
            if self._table is not None and self._table[5] is not None:
                self._table[5] += 1
                self._table[2] = max(self._table[2], self._table[5])
        if "data-claim-id" in attrs:
            key = attrs["data-claim-id"]
            if tag != "tr" or self.section != "核验" or not key or key in self.rows:
                self.errors.append(f"核验行位置或编号异常 #{key}")
            self.row = key
            self.rows[key] = {"verdict": attrs.get("data-verdict"), "cells": [], "links": []}
        if self.row is not None and tag == "a":
            self._link = [attrs.get("href"), []]
        if "data-count" in attrs:
            key = attrs["data-count"]
            if (tag != "span" or self.section != "cover" or key not in VERDICTS
                    or key in self.counts):
                self.errors.append(f"封面计数位置或重复字段 {key}")
            else:
                found = [(m.start(), m.group(1)) for m in re.finditer(
                    r"(?<!不)(?<!非)(属实|注水|未证|错误)", self._cover_tail)]
                last = max(found)[1] if found else None
                self.count_labels[key] = last
            self.count = key
            self.counts[key] = []

    OPTIONAL_END = {"li", "p", "tr", "td", "th", "dt", "dd", "option",
                    "thead", "tbody", "tfoot", "html", "head", "body"}

    def handle_endtag(self, tag):
        if tag not in self.VOID:
            if self._tags and self._tags[-1] == tag:
                self._tags.pop()
            elif tag in self._tags:
                while self._tags and self._tags[-1] != tag:
                    unclosed = self._tags.pop()
                    if unclosed not in self.OPTIONAL_END:
                        self.errors.append(f"未闭合标签 <{unclosed}>（在 </{tag}> 前）")
                self._tags.pop()
            elif tag not in self.OPTIONAL_END:
                self.errors.append(f"多余的闭合标签 </{tag}>")
        if self._skip:
            if self._skip[-1][0] == tag:
                _, reason = self._skip.pop()
                if reason == "style" and css_external("".join(self._style_text)):
                    self.errors.append("外部 CSS 资源 <style>")
            return
        if tag == "section":
            self.section = None
        if tag == "tr":
            self.row = None
        if tag == "span":
            self.count = None
        if tag in ("td", "th") and self._cell is not None:
            cell = "".join(self._cell).strip()
            if tag == "th" and self.section == "核验":
                self.header_cells.append(cell)
            if self.row is not None:
                self.rows[self.row]["cells"].append(cell)
            if self._table is not None:
                if visible(cell):
                    self._table[3] += 1
                else:
                    self._table[4] += 1
                if self._table[6]:
                    self._table[6][-1].append(cell)
            self._cell = None
        if tag == "a" and self._link is not None:
            if self.row is not None:
                self.rows[self.row]["links"].append(
                    (self._link[0], "".join(self._link[1]).strip()))
            self._link = None
        if tag == "table" and self._table is not None:
            self.templates.append(tuple(self._table[:5]) + (self._table[6],))
            self._table = None

    def handle_data(self, data):
        if self._skip:
            if self._skip[-1][1] == "style":
                self._style_text.append(data)
            return
        self.text.append(data)
        if self.section is not None:
            self.sections[self.section].append(data)
            if self.section == "cover":
                self.cover_text.append(data)
                if self.count is None:
                    self._cover_tail = (self._cover_tail + data)[-40:]
        if self._cell is not None:
            self._cell.append(data)
        if self._link is not None:
            self._link[1].append(data)
        if self.count is not None:
            self.counts[self.count].append(data)


def check_build(root, spec, claims):
    html = read_text(root, "build/index.html")
    report = Report()
    try:
        report.feed(html)
        report.close()
    except (ValueError, AssertionError):
        raise ValueError("build/index.html 解析失败，请检查 HTML 标记") from None
    errors = report.errors + check_wording("index.html", "".join(report.text))
    for tag in report._tags:
        if tag not in Report.OPTIONAL_END:
            errors.append(f"未闭合标签 <{tag}>（文档结束仍未关闭）")
    if len([c for c in report.header_cells if visible(c)]) < 3:
        errors.append("核验区表头须有至少 3 个非空 th 单元格（原话/判定/证据）")
    if len(html.encode()) <= 10000:
        errors.append("index.html 须超过 10000 字节")
    for name in spec["required_sections"]:
        if not visible("".join(report.sections.get(name, []))):
            errors.append(f"缺少非空 section #{name}")
    blanks = [t for t in report.templates if t[0] == "blank"]
    examples = [t for t in report.templates if t[0] == "example"]
    if not blanks or len(blanks) != len(examples):
        errors.append("模板区须有等量的空白表和算例表")
    for kind, tables in (("空白表", blanks), ("算例表", examples)):
        for _, rows, cols, nonempty, empty, _grid in tables:
            if rows < 2 or cols < 2 or nonempty < 2:
                errors.append(f"模板{kind}为空表或结构不足（须至少 2 行 2 列且有字段名）")
            if kind == "空白表" and empty < 1:
                errors.append("模板空白表须留可填写的空格")
            if kind == "算例表" and empty:
                errors.append("模板算例表须逐格填好，不得留空")
    for b, e in zip(blanks, examples):
        if b[1:3] != e[1:3] or [len(r) for r in b[5]] != [len(r) for r in e[5]]:
            errors.append("模板空白表与算例表行列结构须逐行对应")
        elif ([r[0] if r else "" for r in b[5]] != [r[0] if r else "" for r in e[5]]
              or b[5][0] != e[5][0]):
            errors.append("模板空白表与算例表表头和行名须一致")
    if set(report.rows) != {c.number for c in claims}:
        errors.append("核验表 ID 集与 claims.md 不一致")
    for c in claims:
        if c.number not in report.rows:
            continue
        row = report.rows[c.number]
        cells = row["cells"]
        if row["verdict"] != c.verdict or len(cells) < 3 or cells[1] != c.verdict:
            errors.append(f"核验行 #{c.number} 第二格判定单元格须恰为「{c.verdict}」"
                          "（列序：原话/判定/证据）")
        if not cells or c.quote not in cells[0]:
            errors.append(f"核验行 #{c.number} 第一格可见单元格中找不到原话")
        if c.checked not in " ".join(cells):
            errors.append(f"核验行 #{c.number} 未展示核对日期 {c.checked}")
        if c.verdict == "未证":
            joined = " ".join(cells)
            if c.evidence not in joined or c.checked not in joined:
                errors.append(f"核验行 #{c.number} 缺查询记录或核对日期")
        else:
            good = [t for href, t in row["links"] if href == c.evidence and visible(t)]
            stray = [href for href, _ in row["links"]
                     if href and href.startswith(("http://", "https://", "//"))
                     and href != c.evidence]
            if not good:
                errors.append(f"核验行 #{c.number} 缺对应证据直链（链接须有可读锚文）")
            if stray:
                errors.append(f"核验行 #{c.number} 含与证据不一致的外链 {stray[0][:60]}")
    counts = Counter(c.verdict for c in claims)
    for m in re.finditer(r"共(?:核验)?\s*([0-9]+)\s*条", "".join(report.cover_text)):
        if int(m.group(1)) != len(claims):
            errors.append(f"封面声称共 {m.group(1)} 条，实际主张 {len(claims)} 条")
    for verdict in VERDICTS:
        shown = "".join(report.counts.get(verdict, [])).strip()
        if shown != str(counts[verdict]):
            errors.append(f"封面 {verdict} 应为 {counts[verdict]}，实际 {shown!r}")
        if report.count_labels.get(verdict) not in (None, verdict):
            errors.append(f"封面计数 {verdict} 前的可见标签写的是"
                          f"「{report.count_labels[verdict]}」，标签与计数须一致")
    return errors


FULLWIDTH = str.maketrans("０１２３４５６７８９．，￥：", "0123456789.,¥:")


def normalize_numbers(text):
    return text.translate(FULLWIDTH)


def price_mentions(text):
    """Yield (amount, snippet) for amounts presented as this product's price.

    ¥ amounts always count. X元 counts only near price words, so deposits,
    refunds and costs mentioned in passing are not mistaken for the price.
    """
    text = normalize_numbers(text)
    for m in re.finditer(r"¥\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", text):
        before = text[max(0, m.start() - 14):m.start()]
        if re.search(r"押金|保证金|退款|成本|费用|运费", before) and \
                not re.search(r"售价|标价|定价|仅需", before):
            continue
        yield Decimal(m.group(1).replace(",", "")), m.group(0)
    for m in re.finditer(r"([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*元", text):
        before = text[max(0, m.start() - 14):m.start()]
        if re.search(r"押金|保证金|退款|成本|费用|运费", before):
            continue
        if re.search(r"售价|价格|仅需|只要|卖|售|报告|标价|定价|¥", before):
            yield Decimal(m.group(1).replace(",", "")), m.group(0)


def check_listing(root, spec, claims=None):
    listing = read_text(root, "listing/listing.md")
    replies = read_text(root, "listing/replies.md")
    compliance = read_text(root, "listing/compliance.md")
    risk = ["必赚", "月入", "包回本", "躺赚"]
    errors = check_wording("listing.md", listing, [*spec["banned_phrases"], *risk])
    errors.extend(check_wording("replies.md", replies, [*spec["banned_phrases"], *risk]))
    lines = [ln for ln in listing.splitlines() if ln.strip()]
    heads = [re.match(r"^(标题|价格|描述)[：:]", ln) for ln in lines[:3]]
    if [m.group(1) if m else None for m in heads] != ["标题", "价格", "描述"]:
        errors.append("listing.md 须以「标题：/价格：/描述：」三行按序开头，描述可续行")
    for key in ("标题", "价格", "描述"):
        if len(re.findall(rf"^{key}[：:]", listing, re.M)) != 1:
            errors.append(f"listing.md「{key}」行须恰有一行")
    prices = re.findall(r"^价格[：:](.*)$", listing, re.M)
    price = re.fullmatch(r"[¥￥]?([0-9]+(?:\.[0-9]{1,2})?)",
                         prices[0].strip()) if len(prices) == 1 else None
    if not price or Decimal(price[1]) != spec["price_cny"]:
        errors.append("listing.md 价格行缺失、重复或与 price_cny 不一致")
    title = re.findall(r"^标题[：:](.*)$", listing, re.M)
    if len(title) != 1 or not visible(title[0]):
        errors.append("listing.md 标题为空")
    desc_match = re.search(r"^描述[：:](.*(?:\n.*)*)$", listing, re.M)
    desc = desc_match.group(1) if desc_match else ""
    if not visible(desc.splitlines()[0] if desc.splitlines() else ""):
        errors.append("listing.md 描述为空")
    if "不构成投资建议" not in desc:
        errors.append("listing.md 描述内须明示「不构成投资建议」")
    for name, text in (("listing.md", listing), ("replies.md", replies)):
        for amount, snippet in price_mentions(text):
            if amount != spec["price_cny"]:
                errors.append(f"{name} 出现与规格不一致的售价 {snippet}"
                              f"（规格 ¥{spec['price_cny']}），改价须同步规格与全部文案")
    if claims:
        counts = Counter(c.verdict for c in claims)
        for name, raw in (("listing.md", listing), ("replies.md", replies)):
            text = normalize_numbers(raw)
            for m in re.finditer(r"([0-9]+)\s*条\s*(?:全)?(属实|注水|未证|错误)", text):
                if re.search(r"第\s*$", text[max(0, m.start() - 3):m.start()]):
                    continue
                if int(m.group(1)) != counts[m.group(2)]:
                    errors.append(f"{name} 声称「{m.group(0)}」，实际{m.group(2)}"
                                  f" {counts[m.group(2)]} 条")
            for m in re.finditer(r"([0-9]+)\s*条\s*(?:主张|核验(?!方法|清单|模板|卡))", text):
                if re.search(r"第\s*$", text[max(0, m.start() - 3):m.start()]):
                    continue
                if int(m.group(1)) != len(claims):
                    errors.append(f"{name} 声称「{m.group(0)}」，实际主张 {len(claims)} 条")
            for verdict in VERDICTS:
                for m in re.finditer(rf"{verdict}\s*[：:]?\s*([0-9]+)\s*条", text):
                    if int(m.group(1)) != counts[verdict]:
                        errors.append(f"{name} 声称「{m.group(0)}」，实际 {counts[verdict]} 条")
    answers = set()
    for key in REPLIES:
        found = re.findall(rf"^{key}[：:](.*)$", replies, re.M)
        if len(found) != 1 or not visible(found[0]) or found[0].strip() in answers:
            errors.append(f"replies.md「{key}」缺失、空白或重复")
        else:
            answers.add(found[0].strip())
    for i, item in enumerate(COMPLIANCE, 1):
        found = re.findall(rf"^- \[.\] C{i}\b.*$", compliance, re.M)
        m = (re.fullmatch(rf"- \[x\] C{i} {re.escape(item)}｜依据：(.*)", found[0])
             if len(found) == 1 else None)
        basis = visible(m.group(1)) if m else ""
        if (not m or len(basis) < 4
                or basis in ("待核", "待填", "待确认", "无", "同上")
                or re.search(r"未核|尚未|待核实|演示样例", basis)):
            errors.append(f"compliance.md C{i} 须保留原项、勾选一次并填写可复查依据")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product", type=Path)
    parser.add_argument("--stage", choices=("spec", "research", "build", "listing", "all"),
                        default="all")
    args = parser.parse_args()
    root, stage = args.product, args.stage
    errors = []
    try:
        spec = check_spec(root)
        print("PASS spec.json")
    except ValueError as exc:
        print("FAIL", exc)
        print("FAILURES ABOVE")
        return 1
    claims = []
    if stage in ("research", "build", "all"):
        try:
            claims, problems = check_research(root, spec)
            errors.extend(problems)
        except ValueError as exc:
            problems = [str(exc)]
            errors.append(str(exc))
        if not problems and stage in ("build", "all"):
            try:
                errors.extend(check_build(root, spec, claims))
            except ValueError as exc:
                errors.append(str(exc))
    if stage in ("listing", "all"):
        try:
            errors.extend(check_listing(root, spec, claims or None))
        except ValueError as exc:
            errors.append(str(exc))
    for error in errors:
        print("FAIL", error)
    print("FAILURES ABOVE" if errors else f"ALL PASS ({stage})")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
