#!/usr/bin/env python3
"""Pre-publish readiness status: what evidence exists, what is still pending.

Usage: python3 scripts/check_ready.py <product>
Exit 0 only when every item has evidence on disk. This never signs off
compliance, review quality, or sales: it lists missing artefacts so a
static ALL PASS is not mistaken for "ready to publish".
"""
import argparse
import hashlib
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product", type=Path)
    root = parser.parse_args().product
    if not root.is_dir():
        print(f"FAIL {root} 不是存在的目录")
        return 2
    items = []

    def add(name, ok, detail):
        items.append((name, ok, detail))

    reviews = sorted((root / "reviews").glob("review-*.md")) if (root / "reviews").is_dir() else []
    scored = [p for p in reviews
              if re.match(r"SCORE:\s*\d+\s*\(\d+,\d+,\d+,\d+,\d+\)",
                          p.read_text(encoding="utf-8", errors="ignore").splitlines()[0]
                          if p.read_text(encoding="utf-8", errors="ignore").splitlines() else "")]
    add("独立评审记录", bool(scored),
        f"{len(scored)} 份带 SCORE 首行的评审" if scored else "缺 reviews/review-*.md（首行 SCORE: 总分 (五维)）")
    images = [p for p in (root / "listing/images").glob("*")
              if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")] \
        if (root / "listing/images").is_dir() else []
    add("上架样张图", len(images) >= 4, f"listing/images 有 {len(images)} 张，需至少 4 张终版实拍")
    pred = root / "prediction-log.md"
    pred_text = pred.read_text(encoding="utf-8", errors="ignore") if pred.is_file() else ""
    filled = all(re.search(rf"^{k}[：:][ \t]*\S", pred_text, re.M)
                 for k in ("预测下限", "预测上限", "依据", "负责人", "提醒方式"))
    add("预测与停机线", filled, "prediction-log.md 已填" if filled else "prediction-log.md 有空字段")
    package = root / "delivery/package.zip"
    html = root / "build/index.html"
    ok, detail = False, "缺 delivery/package.zip"
    if package.is_file() and html.is_file():
        try:
            with zipfile.ZipFile(package) as zf:
                names = zf.namelist()
                inner = zf.read("index.html") if names == ["index.html"] else b""
            same = hashlib.sha256(inner).hexdigest() == \
                hashlib.sha256(html.read_bytes()).hexdigest()
            ok = names == ["index.html"] and same
            detail = ("包内仅 index.html 且与 build 版摘要一致" if ok
                      else f"包内文件 {names}，与 build 版摘要{'一致' if same else '不一致'}")
        except (OSError, zipfile.BadZipFile, KeyError) as exc:
            detail = f"交付包无法解包 ({type(exc).__name__})"
    add("终版交付包试收", ok, detail)
    snapshots = sorted((root / "reviews").glob("snapshot-round*")) \
        if (root / "reviews").is_dir() else []
    add("迭代快照", bool(snapshots),
        f"{len(snapshots)} 个快照目录" if snapshots else "缺 reviews/snapshot-round<N>/")
    pending = 0
    for name, ok, detail in items:
        print(f"{'READY' if ok else '待完成'} {name}：{detail}")
        pending += not ok
    print(f"pending={pending}")
    return 1 if pending else 0


if __name__ == "__main__":
    sys.exit(main())
