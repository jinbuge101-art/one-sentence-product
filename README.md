# 一句话一个产品 · One Sentence, One Product

把一篇长文做成买家能逐条复查的核验报告，附可直接使用的模板和上架草稿。先约定交付标准，再查原话、做报告、交给独立评审试用。**AI 备稿和检查，用户手动发布**。

历史案例将 Elad Gil 长文拆为 27 条主张，定价 ¥9.9，四轮模拟买家评审从 62 到 87 分。见[实案复盘](docs/SOP.md)。本轮对工具本身的评分与实测另见 [UPGRADE-LOG.md](UPGRADE-LOG.md)。

## 先试一次逐字核对

在仓库根目录用 Python 3.9+ 运行，无需联网、密钥或第三方包。

```bash
python3 scripts/check_claims.py examples/reading-room
python3 scripts/check_product.py examples/reading-room --stage research
```

[阅览室样例](examples/reading-room/research/claims.md)使用虚构材料和占位网址。预期有效行 10/10，属实 7、注水 1、未证 1、错误 1。第 5 行主张的「48 个阅览座位」可定位到原文第 15 行第 1 列。样例只覆盖调研阶段。

要看失败提示，可以复制后把表里的 48 改成 49，保留原文。以下最后一条命令**预期退出 1**，提示 `claims.md:7 #5` 未逐字命中。

```bash
demo=$(mktemp -d)
cp -R examples/reading-room "$demo/product"
python3 -c 'import pathlib, sys; p=pathlib.Path(sys.argv[1]); p.write_bytes(p.read_bytes().replace(b"48", b"49", 1))' "$demo/product/research/claims.md"
python3 scripts/check_claims.py "$demo/product"
```

## 制作自己的商品

1. 运行 `python3 scripts/init_product.py my-product`。它只补缺失文件。按[填好的规格示例](examples/reading-room/spec.json)填写 `my-product/spec.json`。选题至少 6/10，且有至少 10 条自然可核验的主张。
2. 按[验收规格与文件格式](docs/acceptance.md)逐步产出下表文件。每做完一个阶段运行对应命令，非零退出先修再继续。旧目录迁移见该文第 5 节。
3. 按[执行 SOP](docs/agent-sop.md)核实链接、试开成品、检查截图与平台规则。把买家评审、前后分数、改了哪句话、如何复测写入脚手架生成的 [reviews/iteration-log.md 模板](docs/iteration-template.md)。试收终版包，记录预测和到期停机线，再由用户决定发布。

| 完成后检查 | 命令 |
|---|---|
| 制作前已约定读者、卖点、价格、来源和门槛 | `python3 scripts/check_product.py my-product --stage spec` |
| 原文、五列主张表、底稿 | `python3 scripts/check_product.py my-product --stage research` |
| 单文件报告、逐行证据、四类计数、模板标记 | `python3 scripts/check_product.py my-product --stage build` |
| 价格、禁词、九组回复、八项合规依据 | `python3 scripts/check_product.py my-product --stage listing` |
| 终版全部静态断言 | `python3 scripts/check_product.py my-product` |
| 发布前文本扫密 | `python3 scripts/secret_scan.py my-product` |

**检查边界**　逐字匹配只证明摘录出现在本地原文。脚本不会访问证据网址、确认事实真伪、核准版权、检查截图或替你试收。未证项记录查过的来源、日期和缺口，允许零条未证。全属实另抽查 3 条。原文和私人工作记录不要放进公开仓库或买家包。

## 交给智能体

将整个 `one-sentence-product/` 目录作为技能包，保留 [SKILL.md](SKILL.md)、`docs/`、`examples/` 和 `scripts/` 的相对位置。也可以直接让智能体阅读入口文件。示例请求如下。

> 按 SKILL.md 验收 examples/reading-room 的调研阶段，逐条定位原话。列出还需要人工核对的证据，保持原文件不变。

手动执行可参考[文章提示词、定价表和上架文案](docs/article.md)。

## 自测与许可

```bash
python3 -m py_compile scripts/*.py tests/*.py
python3 -m unittest discover -s tests -v
python3 scripts/secret_scan.py .
```

测试使用临时目录，不写入示例。项目按 [MIT](LICENSE) 发布。见[灵感来源与许可注意事项](docs/credits.md)。不承诺任何收益，使用者须核对目标平台当日规则与材料使用权限。
