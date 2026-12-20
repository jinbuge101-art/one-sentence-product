#!/usr/bin/env python3
"""Create missing files only. Run again to add new templates to an old product."""
import argparse
import json
from pathlib import Path

SECTIONS = ("cover", "观点", "传播", "核验", "利益", "清单", "模板", "计划", "FAQ", "来源")
REPLIES = ("报告", "名人", "原文", "交付", "投资", "退款", "优惠", "目录", "手机")
COMPLIANCE = (
    "无收益承诺，明示不构成投资建议",
    "互动已核实，传播数据有日期",
    "赠品话术符合当日平台规则",
    "无未授权转载或译文分发",
    "样张已实拍并按需打码",
    "无引流、夸大及未证卖点",
    "交付、退换和拍前确认已说明",
    "封面、正文、文案计数一致",
)


def templates():
    spec = {
        "source_url": "",
        "audience": "",
        "selling_point": "",
        "price_cny": 9.9,
        "min_claims": 10,
        "required_sections": SECTIONS,
        "banned_phrases": [],
    }
    comparison = Path(__file__).resolve().parents[1] / "docs/iteration-template.md"
    return {
        "spec.json": json.dumps(spec, ensure_ascii=False, indent=2) + "\n",
        "research/claims.md": (
            "| 编号 | 主张原话 | 判定 | 证据链接或缺口 | 核对日期 |\n"
            "|---|---|---|---|---|\n"
        ),
        "listing/listing.md": "标题：\n价格：\n描述：\n",
        "listing/replies.md": "".join(f"{key}：\n" for key in REPLIES),
        "listing/compliance.md": "".join(
            f"- [ ] C{i} {item}｜依据：\n" for i, item in enumerate(COMPLIANCE, 1)
        ),
        "reviews/iteration-log.md": comparison.read_text(encoding="utf-8"),
        "prediction-log.md": (
            "预测下限：\n预测上限：\n依据：\n发布时刻：待发布\n复盘时刻：待发布\n"
            "停机线：到期零意向，向用户报告并由用户决定下架或改价\n负责人：\n提醒方式：\n"
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product", type=Path)
    base = parser.parse_args().product
    try:
        for directory in ("research", "build", "listing/images", "reviews", "delivery"):
            (base / directory).mkdir(parents=True, exist_ok=True)
        for name, body in templates().items():
            path = base / name
            if path.exists():
                if not path.is_file():
                    parser.error(f"{name} 已存在且不是文件")
                print(f"KEEP {name}")
                continue
            with path.open("x", encoding="utf-8") as f:
                f.write(body)
            print(f"NEW  {name}")
    except OSError as exc:
        parser.error(str(exc))
    print("请先补齐 spec.json，再运行 check_product.py 的 --stage spec")


if __name__ == "__main__":
    main()
