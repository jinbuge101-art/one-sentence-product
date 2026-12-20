# 阅览室样例（虚构演示）

地点、公告、网址均为虚构，只示范文件形态与标记约定，不是真实商品。

- `research/`：原文、五列主张表、底稿、选题打分、模拟证据台账。
- `build/index.html`：可直接打开的完整演示报告（断网可读）。
- `listing/`：文案、九组回复、合规清单、四张演示样张图（生成图，非实拍）。合规项**故意未勾选**——演示未核
  当日平台规则，不能代勾；所以 `--stage listing` 对本样例预期失败，
  失败点应只有 C1–C8 未勾选。

预期结果（在仓库根目录运行）：

```bash
python3 scripts/check_claims.py examples/reading-room            # 退出 0
python3 scripts/check_product.py examples/reading-room --stage research  # 退出 0
python3 scripts/check_product.py examples/reading-room --stage build     # 退出 0
python3 scripts/check_product.py examples/reading-room --stage listing   # 预期退出 1（合规未勾）
python3 scripts/check_ready.py examples/reading-room             # 预期退出 1（无评审/预测/交付包/快照/试收确认，样张图为演示图）
```
