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
        "核验": "<table><tr><th>原话</th><th>判定</th><th>证据</th></tr>"
              + "".join(rows) + "</table>",
        "模板": '<table data-template="blank"><tr><th>检查项</th><th>结果</th></tr>'
              '<tr><td>开放时间</td><td></td></tr></table>'
              '<table data-template="example"><tr><th>检查项</th><th>结果</th></tr>'
              '<tr><td>开放时间</td><td>周六 9 时</td></tr></table>',
    }
    sections = "".join(f'<section id="{key}">{contents.get(key, key)}</section>'
                       for key in json.loads(read(product / SPEC))["required_sections"])
    # Pad for the 10,000 byte floor without bundling a large HTML fixture.
    write(product / HTML, "<!doctype html><html><body>" + sections +
          "<p>离线测试文本</p>" * 400 + "</body></html>")
    write(product / LISTING, "标题：出行核验表\n价格：9.9\n描述：虚构练习，不构成投资建议。\n")
    keys = ("报告", "名人", "原文", "交付", "投资", "退款", "优惠", "目录", "手机")
    write(product / "listing/replies.md",
          "".join(f"{key}：关于{key}的答复。\n" for key in keys))
    path = product / "listing/compliance.md"
    write(path, read(path).replace("[ ]", "[x]")
          .replace("依据：演示样例未核当日平台规则，发布前逐项核查后勾选", "依据：测试记录"))


# One edit per sample. The last column is the diagnostic that must actually fire.
CASES = [
    (SPEC, "需要核对开放时段的读者", "", "audience"),
    (CLAIMS, "48 个", "49 个", "逐字命中"),
    (CLAIMS, "https://example.org/notice#start", "", "直链"),
    (CLAIMS, "2026-05-12", "2026-02-29", "核对日期"),
    (CLAIMS, "| 2 |", "| 1 |", "编号"),
    (CLAIMS, "；缺口：尚无暑期安排", "", "未证须填"),
    (CLAIMS, "| 错误 |", "| 猜测 |", "判定须为"),
    (DRAFT, "#9 注水", "#9 属实", "须一致"),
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
            ('data-verdict="错误"', 'data-verdict="属实"', "判定单元格"),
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


class ReviewRegressionTests(unittest.TestCase):
    """Regressions from the 2026-12-20 buyer review (probes Q/H/L/S/R)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.product = Path(tmp.name) / "product"
        make_product(self.product)

    def check(self, code, expected, *options, script=CHECK):
        result = run_cli(self.product, *options, script=script)
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback", output)
        self.assertEqual(result.returncode, code, output)
        self.assertIn(expected, output)
        return output

    def mutate(self, name, old, new):
        path = self.product / name
        text = read(path)
        self.assertIn(old, text)
        write(path, text.replace(old, new, 1))
        return text

    def test_overlapping_quotes_opposite_verdicts_rejected(self):
        self.mutate(CLAIMS, "一楼有 48 个阅览座位。", "所有座位都能提前预约")
        self.check(1, "判定相反", script="check_claims.py")

    def test_future_and_pre_source_dates_rejected(self):
        original = self.mutate(CLAIMS, "2026-05-12", "2099-12-31")
        self.check(1, "在未来", script="check_claims.py")
        write(self.product / CLAIMS, original.replace("2026-05-12", "2025-05-12", 1))
        self.check(1, "早于原文日期", script="check_claims.py")

    def test_invisible_or_trivial_gap_rejected(self):
        original = self.mutate(CLAIMS, "尚无暑期安排", "\u200b")
        self.check(1, "可见内容", script="check_claims.py")
        write(self.product / CLAIMS,
              original.replace("查过：当月活动日历；缺口：尚无暑期安排", "查过：无；缺口：无"))
        self.check(1, "可见内容", script="check_claims.py")

    def test_topic_gate_and_draft_sections(self):
        topic = self.product / "research/topic-score.md"
        write(topic, read(topic).replace("传播热度：1", "传播热度：0")
              .replace("主张可核验：2", "主张可核验：0")
              .replace("免费替代缺口：2", "免费替代缺口：0"))
        self.check(1, "低于 6 分", "--stage", "research")
        write(topic, read(topic).replace("传播热度：0", "传播热度：1")
              .replace("主张可核验：0", "主张可核验：2")
              .replace("免费替代缺口：0", "免费替代缺口：2"))
        draft = read(self.product / DRAFT)
        write(self.product / DRAFT, "## 结论 核验 利益 清单 未闭合\n" + draft)
        self.check(1, "合并了多节", "--stage", "research")

    def test_html_external_variants_and_prose_mention(self):
        original = read(self.product / HTML)
        for frag, code, msg in [
            ('<img srcset="data:image/gif;base64,AA== 1x, https://example.org/2.png 2x">',
             1, "srcset"),
            ('<div style="background:&#117;rl(https://example.org/p)">图</div>', 1, "CSS"),
            ('<style>body{background-image:image-set("https://example.org/x.png" 1x)}</style>',
             1, "CSS"),
            ('<iframe srcdoc="&lt;img src=&quot;https://example.org/a.png&quot;&gt;"></iframe>',
             1, "srcdoc"),
            ('<p>教程中请勿使用 @import</p>', 0, "ALL PASS"),
        ]:
            write(self.product / HTML, original.replace("<body>", "<body>" + frag, 1))
            self.check(code, msg, "--stage", "build")

    def test_html_visible_content_must_match(self):
        original = read(self.product / HTML)
        cases = [
            ("<td>属实</td>", "<td>不属实</td>", "判定单元格"),
            ('属实<span data-count="属实">', '错误<span data-count="属实">', "可见标签"),
            ('<a href="https://example.org/seats#floor1">出处</a>',
             '<a href="https://example.org/loans#limit">出处</a>'
             '<a href="https://example.org/seats#floor1"></a>', "不一致的外链"),
            ("<td>一楼有 48 个阅览座位。</td>",
             "<td>一楼有 49 个阅览座位。<span hidden>一楼有 48 个阅览座位。</span></td>",
             "找不到原话"),
        ]
        for old, new, msg in cases:
            write(self.product / HTML, original.replace(old, new, 1))
            self.check(1, msg, "--stage", "build")
        write(self.product / HTML, original.replace(
            '<table data-template="blank">', '<table data-template="blank" hidden>', 1))
        self.check(1, "等量", "--stage", "build")

    def test_listing_price_count_and_order(self):
        original = read(self.product / LISTING)
        write(self.product / LISTING, original.replace("出行核验表", "99 条全属实，今日仅需 ¥29.9"))
        out = self.check(1, "不一致的售价")
        self.assertIn("实际属实 7 条", out)
        write(self.product / LISTING,
              "描述：无需核验\n价格：9.9\n标题：不构成投资建议\n")
        self.check(1, "按序开头", "--stage", "listing")
        replies = self.product / "listing/replies.md"
        write(replies, read(replies).replace("关于报告的答复。", "售价 ¥99.00，拍后发货。"))
        write(self.product / LISTING, original)
        self.check(1, "replies.md 出现与规格不一致的售价", "--stage", "listing")

    def test_secret_scan_shapes_and_misuse(self):
        scan_dir = self.product / "scan"
        scan_dir.mkdir()
        fake = "github_pat_" + "A" * 30
        write(scan_dir / ".env", fake + "\n")
        write(scan_dir / "a.yaml", '{"pass' + 'word":"FAKE_ONLY"}\n')
        write(scan_dir / "secret_scan_notes.md", "sk-proj-" + "B" * 40 + "\n")
        result = run_cli(scan_dir, script="secret_scan.py")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("hits=3", result.stdout)
        self.assertNotIn(fake, result.stdout)  # log must not echo the value
        missing = run_cli(self.product / "nope", script="secret_scan.py")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("未扫描", missing.stdout)

    def test_helper_tools(self):
        quotes = self.product / "quotes.txt"
        write(quotes, "甲|乙  12%。\n第二句。\n")
        result = run_cli(quotes, "--header", script="make_claims.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(r"甲\|乙  12%。", result.stdout)
        self.assertIn("待判定", result.stdout)
        ready = run_cli(self.product, script="check_ready.py")
        self.assertEqual(ready.returncode, 1)
        self.assertIn("待完成 独立评审记录", ready.stdout)
        logged = run_cli(self.product, "--round", "1", "--score", "75",
                         "--dims", "15,12,16,16,16", "--note", "测试",
                         script="log_round.py")
        self.assertEqual(logged.returncode, 0, logged.stdout + logged.stderr)
        self.assertIn("SCORE: 75 (15,12,16,16,16)",
                      read(self.product / "reviews/iteration-log.md"))


    def test_header_th_and_unclosed_tag_rejected(self):
        html = read(self.product / HTML)
        write(self.product / HTML, html.replace("<th>原话</th>", "<td>原话</td>")
              .replace("<th>判定</th>", "<td>判定</td>")
              .replace("<th>证据</th>", "<td>证据</td>"))
        result = run_cli(self.product, "--stage", "build")
        self.assertEqual(result.returncode, 1)
        self.assertIn("th", result.stdout + result.stderr)
        write(self.product / HTML, html.replace("</body>", "<div>unclosed</body>"))
        result = run_cli(self.product, "--stage", "build")
        self.assertEqual(result.returncode, 1)
        self.assertIn("未闭合标签 <div>", result.stdout + result.stderr)

    def test_round2_probes(self):
        # E6/E7 normal copy must pass; E8/E9/E27 wrong numbers must fail (all stage)
        listing = read(self.product / LISTING)
        write(self.product / LISTING,
              listing + "第 6 条错误。馆内押金 50 元，报告售价 ¥9.9。附 3 条核验方法。\n")
        self.check(0, "ALL PASS")
        for bad in ("属实：99 条", "本报告另售 ９９ 元", "本报告售价 1,009.9 元"):
            write(self.product / LISTING, listing + bad + "\n")
            self.check(1, "FAIL listing.md")
        write(self.product / LISTING, listing)
        # self-closing external img, hidden external, template-inert quote
        html = read(self.product / HTML)
        write(self.product / HTML, html.replace(
            "<body>", '<body><img src="other.jpg" />', 1))
        self.check(1, "外部资源", "--stage", "build")
        write(self.product / HTML, html.replace(
            "<body>", '<body><div hidden><img src="https://example.org/x.png"></div>', 1))
        self.check(1, "外部资源", "--stage", "build")
        write(self.product / HTML, html.replace(
            "<body>", '<body><ul><li>甲<li>乙</ul><p>一段<p>二段</p>', 1))
        self.check(0, "ALL PASS", "--stage", "build")
        # verdict cell role: anchor text cannot impersonate the verdict cell
        write(self.product / HTML, html.replace(
            "<td>属实</td>", "<td>错误</td>", 1).replace(
            ">出处</a>", ">属实</a>", 1))
        self.check(1, "判定单元格", "--stage", "build")
        write(self.product / HTML, html)
        # topic duplicate/invalid lines and empty basis
        topic = self.product / "research/topic-score.md"
        write(topic, read(topic) + "传播热度：9\n")
        self.check(1, "传播热度", "--stage", "research")

    def test_ready_rejects_fake_evidence(self):
        (self.product / "reviews").mkdir(exist_ok=True)
        write(self.product / "reviews/review-round1.md", "SCORE: 999 (0,0,0,0,0)\n")
        result = run_cli(self.product, script="check_ready.py")
        self.assertEqual(result.returncode, 1)
        self.assertIn("待完成 独立评审记录", result.stdout)
        self.assertIn("待完成 用户试收确认", result.stdout)


if __name__ == "__main__":
    unittest.main()
