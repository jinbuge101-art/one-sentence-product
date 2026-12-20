"""Black-box CLI regression tests. Temporary files only, no downloads or accounts."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/reading-room"
CLAIMS = "research/claims.md"
DRAFT = "research/report-draft.md"
HTML = "build/index.html"
LISTING = "listing/listing.md"
SPEC = "spec.json"
CHECK = "check_product.py"


def run_cli(product, *options, script=CHECK):
    return subprocess.run(
        [sys.executable, "-B", ROOT / "scripts" / script, product, *options],
        capture_output=True, encoding="utf-8", timeout=10,
    )


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, text):
    path.write_text(text, encoding="utf-8")


def make_product(product):
    """Small synthetic fixture for static checks only, unsuitable for publication."""
    shutil.copytree(EXAMPLE, product)
    run_cli(product, script="init_product.py").check_returncode()
    counts = {"属实": 7, "注水": 1, "未证": 1, "错误": 1}
    cover = "".join(f'{key}<span data-count="{key}">{n}</span>' for key, n in counts.items())
    rows = []
    for line in read(product / CLAIMS).splitlines()[2:]:
        num, quote, verdict, evidence, day = line.strip("|").split(" | ")
        if verdict != "未证":
            evidence = f'<a href="{evidence}">出处</a>'
        rows.append(f'<tr data-claim-id="{num.strip()}" data-verdict="{verdict}">'
                    f'<td>{quote}</td><td>{verdict}</td><td>{evidence} {day}</td></tr>')
    contents = {
        "cover": cover,
        "核验": "<table>" + "".join(rows) + "</table>",
        "模板": '<table data-template="blank"><tr><td>开放时间</td></tr></table>'
              '<table data-template="example"><tr><td>周六 9 时</td></tr></table>',
    }
    sections = "".join(f'<section id="{key}">{contents.get(key, key)}</section>'
                       for key in json.loads(read(product / SPEC))["required_sections"])
    # Pad for the 10,000 byte floor without bundling a large HTML fixture.
    write(product / HTML, "<!doctype html><html><body>" + sections +
          "<p>离线测试文本</p>" * 400 + "</body></html>")
    write(product / LISTING, "标题：出行核验表\n价格：9.9\n描述：虚构练习，不构成投资建议。\n")
    path = product / "listing/replies.md"
    write(path, "".join(f"{line}关于{line[:-1]}的答复。\n" for line in read(path).splitlines()))
    path = product / "listing/compliance.md"
    write(path, read(path).replace("[ ]", "[x]").replace("依据：", "依据：测试记录"))


# One edit per sample. The last column is the diagnostic that must actually fire.
CASES = [
    (SPEC, "需要核对开放时段的读者", "", "audience"),
    (CLAIMS, "48 个", "49 个", "逐字命中"),
    (CLAIMS, "https://example.org/notice#start", "", "直链"),
    (CLAIMS, "2026-05-12", "2026-02-29", "核对日期"),
    (CLAIMS, "| 2 |", "| 1 |", "编号"),
    (CLAIMS, "；缺口：尚无暑期安排", "", "未证须填"),
    (CLAIMS, "| 错误 |", "| 猜测 |", "判定须为"),
    (DRAFT, "#9 注水", "#9 属实", "顺序和判定"),
    (HTML, 'data-count="属实">7', 'data-count="属实">8', "封面"),
    (HTML, 'claim-id="1"', 'claim-id="11"', "ID 集"),
    (HTML, 'claim-id="1"', 'claim-id="2"', "编号异常"),
    (HTML, 'notice#start', 'notice#end', "证据直链"),
    (HTML, "<body>", '<body><img src="other.jpg">', "外部资源"),
    (HTML, "<body>", '<body><script src="other.js"></script>', "外部资源"),
    (LISTING, "价格：9.9", "价格：19.9", "price_cny"),
    (LISTING, "出行核验表", "随到随有座", "禁词"),
    (LISTING, "出行核验表", "稳赚", "禁词"),
    ("listing/replies.md", "手机：", "电话：", "手机"),
    ("listing/compliance.md", "[x] C8", "[x] C7", "C8"),
]


class ProductTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.product = Path(tmp.name) / "测试 product"
        make_product(self.product)

    def check(self, code, expected, *options, script=CHECK):
        result = run_cli(self.product, *options, script=script)
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback", output)
        self.assertEqual(result.returncode, code, output)
        self.assertIn(expected, output)

    def test_stages(self):
        for stage in ("spec", "research", "build", "listing", "all"):
            with self.subTest(stage=stage):
                self.check(0, f"ALL PASS ({stage})", "--stage", stage)
        self.check(2, "invalid choice", "--stage", "reserch")

    def test_mutations(self):
        for file, old, new, message in CASES:
            with self.subTest(file=file, before=old, after=new):
                path = self.product / file
                original = read(path)
                self.assertIn(old, original)
                write(path, original.replace(old, new, 1))
                try:
                    self.check(1, message)
                finally:
                    write(path, original)

    def test_init_keeps_work_and_empty_spec_blocks(self):
        for name in (SPEC, CLAIMS, "reviews/iteration-log.md"):
            path = self.product / name
            write(path, "已有工作")
            self.check(0, f"KEEP {name}", script="init_product.py")
            self.assertEqual(read(path), "已有工作")
        (self.product / SPEC).unlink()
        self.check(1, "spec.json", "--stage", "listing")
        self.check(0, "NEW  spec.json", script="init_product.py")
        self.check(1, "source_url", "--stage", "spec")

    def test_spec_controls_checks(self):
        spec = json.loads(read(self.product / SPEC))
        for key, value, failure in [
            ("min_claims", 9, "min_claims"),
            ("min_claims", 11, "至少 11"),
            ("min_claims", True, "min_claims"),
            ("source_url", "https://example.org/changed", "来源须与 spec 一致"),
            ("required_sections", spec["required_sections"] + ["勘误"], "缺少非空 section #勘误"),
            ("price_cny", 0, "price_cny"),
            ("banned_phrases", "出行", "banned_phrases"),
        ]:
            with self.subTest(key=key, value=value):
                write(self.product / SPEC, json.dumps({**spec, key: value}))
                self.check(1, failure)
        write(self.product / SPEC, '{"price_cny":9, "price_cny":8}')
        self.check(1, "重复字段")
        write(self.product / SPEC, "{")
        self.check(1, "line 1")

    def test_no_unverified_is_allowed(self):
        path = self.product / CLAIMS
        write(path, read(path).replace("未证 | 查过：当月活动日历；缺口：尚无暑期安排",
                                       "属实 | https://example.org/summer"))
        write(self.product / DRAFT, read(self.product / DRAFT).replace("#10 未证", "#10 属实"))
        self.check(0, "未证=0", "--stage", "research")

    def test_unverified_quote_must_remain_in_report_but_not_in_ads(self):
        spec = json.loads(read(self.product / SPEC))
        phrase = "暑假还会增设夜读场"
        spec["banned_phrases"].append(phrase)
        write(self.product / SPEC, json.dumps(spec))
        self.check(0, "ALL PASS")
        replies = self.product / "listing/replies.md"
        write(replies, read(replies).replace("关于报告的答复", phrase))
        self.check(1, "replies.md 命中禁词")

    def test_build_contract(self):
        path = self.product / HTML
        original = read(path)
        for before, after, failure in [
            ("<body>", "<style>body {background:url('remote.png')}</style><body>", "CSS"),
            ('id="FAQ"', 'id="常见问题"', "#FAQ"),
            ("data-template=\"example\"", "data-template=\"blank\"", "算例表"),
            ('data-verdict="错误"', 'data-verdict="属实"', "#6 原话或判定"),
            ("查过：当月活动日历", "未查询", "#10 缺查询记录"),
            ("</table>", "<tr><td>遗漏的主张</td></tr></table>", "带编号的 tr"),
        ]:
            with self.subTest(after=after):
                self.assertIn(before, original)
                write(path, original.replace(before, after, 1))
                self.check(1, failure, "--stage", "build")
        style = "<style>body{background:url('data:image/png;base64,AA==')}</style>"
        write(path, original.replace("<body>", style + "<body>"))
        self.check(0, "ALL PASS", "--stage", "build")

    def test_standalone_legacy_escaped_pipe_and_exact_match(self):
        write(self.product / "research/original.md", "开头\n引文甲|乙  12%。\n")
        table = ("| # | 主张原话 | 判定 | 证据链接 | 日期 |\n|---|---|---|---|---|\n"
                 "| 1 | 甲\\|乙  12%。 | 属实 | https://example.org/a | 2024-02-29 |\n")
        write(self.product / CLAIMS, table)
        self.check(0, "original.md:2:3", script="check_claims.py")
        for change in ("乙 12%。", "乙  12%.", "乙  12％。"):
            write(self.product / CLAIMS, table.replace("乙  12%。", change))
            self.check(1, "claims.md:3 #1", script="check_claims.py")

    def test_bad_rows_and_unreadable_input(self):
        path = self.product / CLAIMS
        original = read(path)
        for before, after, failure in [
            ("https://example.org/notice#start", "https://", "直链"),
            ("试运行从 5 月 1 日开始。", "周六上午九点开门。", "原话重复"),
            ("试运行从 5 月 1 日开始。", "作者：虚构示例编辑组", "逐字命中"),
            ("| 1 |", "| 1 | 多列 |", "5 列"),
            ("| 1 | 试运行从 5 月 1 日开始。", "| 1 | ", "原话为空"),
            ("| 编号", "| 异常", "表头"),
        ]:
            with self.subTest(after=after):
                write(path, original.replace(before, after))
                self.check(1, failure, script="check_claims.py")
        path.write_bytes(b"\xff")
        self.check(1, "UTF-8", script="check_claims.py")
        path.unlink()
        self.check(1, "claims.md", script="check_claims.py")


if __name__ == "__main__":
    unittest.main()
