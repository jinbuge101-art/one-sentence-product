# 验收规格与文件格式

在仓库根目录运行命令，最后一个目录参数指商品目录。所有文本用 UTF-8。退出码 0 表示所选检查通过，1 表示内容或文件错误，2 表示命令用法错误。遇到非零退出，按输出修正后重跑当前阶段。

| 命令 | 读哪些文件 | 通过条件 |
|---|---|---|
| `python3 scripts/check_product.py product --stage spec` | spec.json | 字段和最低标准有效 |
| `python3 scripts/check_claims.py product` | original.md、claims.md | 至少一行，逐行完全匹配且格式有效，适合写表时试跑 |
| `python3 scripts/check_product.py product --stage research` | spec、选题表、原文、主张表、底稿 | 选题过门槛，达到规格条数，来源、底稿和表一致 |
| `python3 scripts/check_ready.py product` | 评审、样张、预测、交付包、快照 | 发布前证据齐全才退出 0，缺件逐项列「待完成」 |
| `python3 scripts/make_claims.py quotes.txt --header` | 每行一条摘录 | 生成编号行，判定/证据/日期为待填占位 |
| `python3 scripts/log_round.py product --round N --score S --dims a,b,c,d,e` | 主张表与关键文件 | 追加带摘要与计数的轮次记录 |
| `python3 scripts/check_product.py product --stage build` | research 全部输入和 index.html | 调研通过，报告与表一致 |
| `python3 scripts/check_product.py product --stage listing` | spec、文案、回复、合规清单 | 可独立检查上架文字 |
| `python3 scripts/check_product.py product` | 上述全部 | 默认 all，在 build 与 listing 之外另核对文案条数声明与主张表实数（单独跑 listing 不查条数） |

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

- `research/topic-score.md` 沿用脚手架：五项各一行 0/1/2 分（传播热度/主张可核验/免费替代缺口/读者行动性/时效窗口），另填「自然可核验主张」整数、「依据」与「未知项」（无未知也要写检索范围）。总分低于 6 或自然主张少于 10 条，research 阶段直接失败停机。查不到的数据记未知并按低分计，不估算填数。

- [research/original.md](../examples/reading-room/research/original.md) 超过 2,000 字节。开头三行依次写 `作者：作者名`、`日期：2026-05-01`、`来源：https://example.org/reading-room`，空一行后粘贴完整原文。核对元数据，不在正文中混入笔记、翻译或补造的句子。
- [research/claims.md](../examples/reading-room/research/claims.md) 只放一张表。标题行和分隔行沿用脚手架。每行首尾保留竖线，五列齐全。示例节选如下，完整调研至少十行。

```md
| 编号 | 主张原话 | 判定 | 证据链接或缺口 | 核对日期 |
|---|---|---|---|---|
| 1 | 一楼有 48 个阅览座位。 | 属实 | https://example.org/seats#floor1 | 2026-05-12 |
| 2 | 据说暑假还会增设夜读场。 | 未证 | 查过：当月活动日历；缺口：尚无暑期安排 | 2026-05-12 |
```

编号从 1 连续递增。原话须为正文内连续、非空、不重复的单行摘录，保留原语言、标点和内部空白。仅去掉单元格两端留白，`\|` 表示字面竖线，`\\` 表示反斜杠。不要外加引号或省略号。脚本报告首次匹配位置，行、列从 1 开始，元数据不参与匹配；元数据头损坏（缺空行等）会单独报错。两条摘录区间重叠却判定相反会被拒绝——同一处原文不能既属实又错误。独立脚本也能对无元数据的纯文本试跑，此时全文参与匹配。

| 判定 | 人工判断 | 第四列 |
|---|---|---|
| 错误 | 证据直接反驳 | 单个 HTTP(S) 裸链接 |
| 注水 | 方向正确但量级或口径夸大 | 同上 |
| 未证 | 尚无足够依据，包括只有搜索摘要 | `查过：来源；缺口：具体缺失内容` |
| 属实 | 证据直接支持且限定条件一致 | 单个 HTTP(S) 裸链接 |

日期为有效公历日期 `YYYY-MM-DD`，且不能在未来、不能早于原文日期。未证行的查过来源与缺口须有可见内容，「无」和不可见字符不算。判定冲突按表从上到下取优先者。允许零条未证，全属实时独立抽查 3 条。证据网址仅做外形检查，须含点分主机名，不带登录信息。人工打开各条链接，核对发布者、日期、原句位置、量纲与利益关系（练习台账见[样例证据台账](../examples/reading-room/research/evidence-ledger.md)）。核对结果写入底稿，查询失败须如实改判。

[research/report-draft.md](../examples/reading-room/research/report-draft.md) 使用 Markdown 标题，「结论、核验、利益、清单、未闭合」五节须分开成节且各自非空。核验节每行按 `- #1 属实，依据及限定条件` 的格式（判定后须有说明），按主张表顺序逐条写在核验节内，程序比对编号和判定并指出首个不一致行。详见 [执行 SOP](agent-sop.md) 的人工要求。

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

- 四类计数须逐项写出，含零值，计数前的可见标签须与计数类别一致。核验区表头使用 `th`，数据单元格 `td` 放在带编号的 `tr` 内。核验行 ID 唯一且集合和主张表一致。逐行校验可见单元格：原话须在单个可见单元格内、判定单元格须恰为判定词、证据链接须有可读锚文且行内不得混入其他外链；`hidden`/`display:none` 的内容不算交付。模板区至少一对空白表和算例，数量相同、行列结构对应、至少 2 行 2 列，空白表留空格、算例逐格填满。人工检查算例是否真能照做。
- 报告用内联 CSS 和脚本，图片用内嵌数据。检查资源属性、每个 `srcset` 候选、实体解码后的内联样式、样式块内的 `@import`/`url()`/`image-set()`、iframe srcdoc 内嵌外链；正文里讲解这些写法不算外链。允许 `<a href>` 跳转证据。脚本不执行 JS、不检查渲染效果，须断网试开并检查手机、桌面、导航和深浅色。

## 4. 上架文字

- `listing/listing.md` 使用 `标题：出行核验表`、`价格：9.9`、`描述：第一句` 三行按序起头且各恰一行，描述可续行，「不构成投资建议」须写在描述内。价格以元计，可以带 ¥。文案与回复里出现的任何售价（¥X 或 X 元）须与规格一致；all 阶段另核对「N 条属实/注水/未证/错误」「N 条主张」等条数声明与主张表实数。完整可验收样例见[样例 listing](../examples/reading-room/listing/listing.md)与[九组回复](../examples/reading-room/listing/replies.md)。
- `listing/replies.md` 沿用脚手架的九个关键词，每行 `关键词：完整回复`，内容非空不重复，参考[文章第 5 节](article.md)。
- `listing/compliance.md` 保留 C1–C8 原文，核对后每项改为 `- [x]` 并在同一行的 `｜依据：` 后填写可复查依据（「待核」「无」和不可见字符不算）。每项只出现一次。人工另记规则链接、日期、截图与素材版本摘要。
- 报告文本、文案、回复均拦截「免费送、保证、稳赚、包赚、一定赚」。文案和回复另查规格附加词，允许核验表按原文引用未证说法。按字面匹配，可能误报或漏掉变体。人工看上下文并核对当日规则。

## 5. 旧目录迁移

先备份商品目录。再次运行 `python3 scripts/init_product.py product` 只补缺失文件（新版会补选题表、底稿骨架等）。旧表头的 `#`、`主张`、`证据链接`、`日期` 仍可识别。把改写句改回逐字摘录，补齐选题表、未证记录、原文头、规格、底稿和 HTML 标记；文案三行顺序、售价与条数声明按新口径复核。已有通用合规占位行、旧回复或预测日志不会自动替换，可在空目录另建一份脚手架对照迁移，逐项复核后再勾选。
