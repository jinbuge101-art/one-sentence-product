# 验收规格与文件格式

在仓库根目录运行命令，最后一个目录参数指商品目录。所有文本用 UTF-8。退出码 0 表示所选检查通过，1 表示内容或文件错误，2 表示命令用法错误。遇到非零退出，按输出修正后重跑当前阶段。

| 命令 | 读哪些文件 | 通过条件 |
|---|---|---|
| `python3 scripts/check_product.py product --stage spec` | spec.json | 字段和最低标准有效 |
| `python3 scripts/check_claims.py product` | original.md、claims.md | 至少一行，逐行完全匹配且格式有效，适合写表时试跑 |
| `python3 scripts/check_product.py product --stage research` | spec、原文、主张表、底稿 | 达到规格条数，来源、底稿和表一致 |
| `python3 scripts/check_product.py product --stage build` | research 全部输入和 index.html | 调研通过，报告与表一致 |
| `python3 scripts/check_product.py product --stage listing` | spec、文案、回复、合规清单 | 可独立检查上架文字 |
| `python3 scripts/check_product.py product` | 上述全部 | 默认 all，等同于 build 与 listing 都通过 |

## 1. 制作前约定 spec.json

`init_product.py` 会生成带空字段的规格，默认不能通过。先看[填好的示例](../examples/reading-room/spec.json)，再填写自己的文件。开工时存一份副本用于同题复测，修改标准要记原因，并重跑受影响阶段。程序只校验当前内容，无法证明填写时间。

| 字段 | 写法及验收方式 |
|---|---|
| `source_url` | 公开原文的 HTTP(S) 直链，和存档头的来源完全一致 |
| `audience`、`selling_point` | 两个非空字符串。写清谁在什么场景用、用完能做什么。买家评审逐项核对承诺 |
| `price_cny` | 正数，最多两位小数，商品页价格必须一致 |
| `min_claims` | 整数，最低 10。承诺 27 条就填 27，另人工核对对外宣称的确切条数 |
| `required_sections` | 保留初始十个锚点，可增加。字符串无空白且不重复 |
| `banned_phrases` | 上架文案与回复专用的附加禁词列表，词条不重复，初始 `[]`。把未证互动、别名及本题禁用卖点的具体说法写入，勿用“未证”等必要的判定词 |

## 2. 调研阶段

- [research/original.md](../examples/reading-room/research/original.md) 超过 2,000 字节。开头三行依次写 `作者：作者名`、`日期：2026-05-01`、`来源：https://example.org/reading-room`，空一行后粘贴完整原文。核对元数据，不在正文中混入笔记、翻译或补造的句子。
- [research/claims.md](../examples/reading-room/research/claims.md) 只放一张表。标题行和分隔行沿用脚手架。每行首尾保留竖线，五列齐全。示例节选如下，完整调研至少十行。

```md
| 编号 | 主张原话 | 判定 | 证据链接或缺口 | 核对日期 |
|---|---|---|---|---|
| 1 | 一楼有 48 个阅览座位。 | 属实 | https://example.org/seats#floor1 | 2026-05-12 |
| 2 | 据说暑假还会增设夜读场。 | 未证 | 查过：当月活动日历；缺口：尚无暑期安排 | 2026-05-12 |
```

编号从 1 连续递增。原话须为正文内连续、非空、不重复的单行摘录，保留原语言、标点和内部空白。仅去掉单元格两端留白，`\|` 表示字面竖线，`\\` 表示反斜杠。不要外加引号或省略号。脚本报告首次匹配位置，行、列从 1 开始，元数据不参与匹配。独立脚本也能对无元数据的纯文本试跑，此时全文参与匹配。

| 判定 | 人工判断 | 第四列 |
|---|---|---|
| 错误 | 证据直接反驳 | 单个 HTTP(S) 裸链接 |
| 注水 | 方向正确但量级或口径夸大 | 同上 |
| 未证 | 尚无足够依据，包括只有搜索摘要 | `查过：来源；缺口：具体缺失内容` |
| 属实 | 证据直接支持且限定条件一致 | 单个 HTTP(S) 裸链接 |

日期为有效公历日期 `YYYY-MM-DD`。判定冲突按表从上到下取优先者。允许零条未证，全属实时独立抽查 3 条。证据网址仅做外形检查，须含点分主机名，不带登录信息。人工打开各条链接，核对发布者、日期、原句位置、量纲与利益关系。核对结果写入底稿，查询失败须如实改判。

[research/report-draft.md](../examples/reading-room/research/report-draft.md) 使用 Markdown 标题，分别包含「结论、核验、利益、清单、未闭合」。核验节每行按 `- #1 属实，依据及限定条件` 的格式，按主张表顺序逐条写，程序比对编号和判定。详见 [执行 SOP](agent-sop.md) 的人工要求。

## 3. 单文件报告

`build/index.html` 超过 10,000 字节。每节用独立、不嵌套且有文本的 `<section id="…">`。初始十节为 `cover`、`观点`、`传播`、`核验`、`利益`、`清单`、`模板`、`计划`、`FAQ`、`来源`。以下展示标记格式，省略的行和章节须补全。

```html
<section id="cover">
  属实 <span data-count="属实">7</span> 条，注水 <span data-count="注水">1</span> 条，
  未证 <span data-count="未证">1</span> 条，错误 <span data-count="错误">1</span> 条。
</section>
<section id="核验"><table>
  <tr data-claim-id="5" data-verdict="属实">
    <td>一楼有 48 个阅览座位。</td><td>属实</td>
    <td><a href="https://example.org/seats#floor1">座位图</a></td>
  </tr>
  <tr data-claim-id="10" data-verdict="未证">
    <td>据说暑假还会增设夜读场。</td><td>未证</td>
    <td>查过：当月活动日历；缺口：尚无暑期安排 2026-05-12</td>
  </tr>
</table></section>
<section id="模板">
  <table data-template="blank"><tr><th>检查项</th><td></td></tr></table>
  <table data-template="example"><tr><th>检查项</th><td>出发前核对闭馆日</td></tr></table>
</section>
```

- 四类计数须逐项写出，含零值。核验区表头使用 `th`，数据单元格 `td` 放在带编号的 `tr` 内。核验行 ID 唯一且集合和主张表一致。逐行校验原话、判定属性和文字、对应证据 href 或未证查询记录和日期。模板区至少一对空白表和算例，数量相同。人工检查算例是否真能照做。
- 报告用内联 CSS 和脚本，图片用内嵌数据。检查常见资源属性和 CSS 外链，允许 `<a href>` 跳转证据。脚本不执行 JS、不检查渲染效果，须断网试开并检查手机、桌面、导航和深浅色。

## 4. 上架文字

- `listing/listing.md` 使用 `标题：出行核验表`、`价格：9.9`、`描述：第一句` 三行起头，描述可续行，须含「不构成投资建议」。价格以元计，可以带 ¥。
- `listing/replies.md` 沿用脚手架的九个关键词，每行 `关键词：完整回复`，内容非空不重复，参考[文章第 5 节](article.md)。
- `listing/compliance.md` 保留 C1–C8 原文，核对后每项改为 `- [x]` 并在同一行的 `｜依据：` 后填写核查依据。每项只出现一次。人工另记规则链接、日期、截图与素材版本摘要。
- 报告文本、文案、回复均拦截「免费送、保证、稳赚、包赚、一定赚」。文案和回复另查规格附加词，允许核验表按原文引用未证说法。按字面匹配，可能误报或漏掉变体。人工看上下文并核对当日规则。

## 5. 旧目录迁移

先备份商品目录。再次运行 `python3 scripts/init_product.py product` 只补缺失文件。旧表头的 `#`、`主张`、`证据链接`、`日期` 仍可识别。把改写句改回逐字摘录，补齐未证记录、原文头、规格、底稿和 HTML 标记。已有通用合规占位行、旧回复或预测日志不会自动替换，可在空目录另建一份脚手架对照迁移，逐项复核后再勾选。
