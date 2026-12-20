#!/usr/bin/env python3
"""Append a machine-filled round row to reviews/iteration-log.md.

Usage: python3 scripts/log_round.py <product> --round 1 --score 75 \\
           --dims 15,12,16,16,16 --note "本轮主修"
Hashes key files and recounts claims so numbers are not hand-copied.
Unverified items stay as-is; the human still writes verdicts and decisions.
"""
import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_claims import read_text, verify_claims  # noqa: E402

KEY_FILES = ("spec.json", "research/claims.md", "build/index.html",
             "listing/listing.md", "listing/replies.md")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product", type=Path)
    parser.add_argument("--round", type=int, required=True)
    parser.add_argument("--score", type=int, required=True)
    parser.add_argument("--dims", required=True, help="五维逗号分隔，如 15,12,16,16,16")
    parser.add_argument("--note", default="")
    args = parser.parse_args()
    dims = [int(x) for x in args.dims.split(",")]
    if len(dims) != 5 or any(not 0 <= d <= 20 for d in dims) or sum(dims) != args.score:
        parser.error("五维须各 0-20 且和等于 --score")
    root = args.product
    try:
        claims, errors = verify_claims(read_text(root, "research/original.md"),
                                       read_text(root, "research/claims.md"))
    except ValueError as exc:
        parser.error(str(exc))
    if errors:
        parser.error("claims 未通过校验，先修再记日志：" + "；".join(errors))
    from collections import Counter
    counts = Counter(c.verdict for c in claims)
    hashes = []
    for name in KEY_FILES:
        path = root / name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12] if path.is_file() else "缺失"
        hashes.append(f"{name}={digest}")
    log = root / "reviews/iteration-log.md"
    log.parent.mkdir(parents=True, exist_ok=True)
    row = (f"\n## 机器记录 · 第 {args.round} 轮\n"
           f"- SCORE: {args.score} ({','.join(map(str, dims))})\n"
           f"- 主张 {len(claims)} 条：属实={counts['属实']} 注水={counts['注水']} "
           f"未证={counts['未证']} 错误={counts['错误']}\n"
           f"- 文件摘要（SHA-256 前 12 位）：{'；'.join(hashes)}\n"
           f"- 本轮主修：{args.note or '（待人工填写）'}\n"
           f"- 评审文件、耗时、费用、采用/回退决定：（待人工填写，未测写未知）\n")
    with log.open("a", encoding="utf-8") as f:
        f.write(row)
    print(f"已追加第 {args.round} 轮记录到 {log}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
