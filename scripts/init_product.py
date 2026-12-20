#!/usr/bin/env python3
"""Scaffold a product directory per SOP. Usage: python3 scripts/init_product.py <dir>"""
import sys
from pathlib import Path
base=Path(sys.argv[1])
for d in ("research","build","listing/images","reviews","delivery"):
    (base/d).mkdir(parents=True, exist_ok=True)
for f,body in {
 "research/claims.md":"| # | 主张原话 | 判定 | 证据链接 | 日期 |\n|---|---|---|---|---|\n",
 "listing/compliance.md":"\n".join(f"- [ ] 合规项{i}" for i in range(1,9))+"\n",
 "prediction-log.md":"预测区间:\n依据:\n验收日期:\n停机线: 到期零意向→下架/改价等用户拍板\n",
}.items():
    p=base/f
    if not p.exists(): p.write_text(body)
print(f"scaffolded {base}")
