#!/usr/bin/env python3
"""Pre-publish readiness status: what evidence exists, what is still pending.

Usage: python3 scripts/check_ready.py <product>
Run it LAST, after packaging. Exit 0 only when every item has evidence on
disk. It cannot judge review independence or sign off for the user: the
acceptance item needs a recorded user confirmation.
"""
import argparse
import hashlib
import re
import sys
import zipfile
from pathlib import Path

IMAGE_MAGIC = {".png": b"\x89PNG", ".jpg": b"\xff\xd8", ".jpeg": b"\xff\xd8",
               ".webp": b"RIFF"}


def read(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None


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

    reviews_dir = root / "reviews"
    scored = []
    if reviews_dir.is_dir():
        for path in sorted(reviews_dir.glob("review-*.md")):
            text = read(path) if path.is_file() else None
            first = text.splitlines()[0] if text and text.splitlines() else ""
            m = re.match(r"SCORE:\s*(\d+)\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,"
                         r"\s*(\d+)\s*,\s*(\d+)\s*\)", first)
            if m:
                total, dims = int(m.group(1)), [int(m.group(i)) for i in range(2, 7)]
                if sum(dims) == total and all(0 <= d <= 20 for d in dims):
                    scored.append(path.name)
    add("独立评审记录", bool(scored),
        f"{len(scored)} 份评分自洽的评审" if scored
        else "缺 reviews/review-*.md（首行 SCORE: 总分 (五维)，五维和须等于总分）")

    images_dir = root / "listing/images"
    images, hashes = [], set()
    if images_dir.is_dir():
        for path in sorted(images_dir.glob("*")):
            if (path.is_file() and path.suffix.lower() in IMAGE_MAGIC
                    and not path.name.startswith("accept-")):
                data = path.read_bytes()
                png_ok = path.suffix.lower() != ".png" or (
                    len(data) > 33 and data[12:16] == b"IHDR"
                    and int.from_bytes(data[16:20], "big") >= 100
                    and int.from_bytes(data[20:24], "big") >= 100)
                if (data.startswith(IMAGE_MAGIC[path.suffix.lower()])
                        and len(data) > 1024 and png_ok):
                    images.append(path.name)
                    hashes.add(hashlib.sha256(data).hexdigest())
    add("上架样张图", len(images) >= 4 and len(hashes) >= 4,
        f"listing/images 有 {len(images)} 张可解码样张（{len(hashes)} 张不同），需至少 4 张终版实拍")

    pred_text = read(root / "prediction-log.md") or ""
    fields = {}
    for key in ("预测下限", "预测上限", "依据", "负责人", "提醒方式", "停机线"):
        m = re.search(rf"^{key}[：:][ \t]*(.*)$", pred_text, re.M)
        fields[key] = m.group(1).strip() if m else ""
    bounds_ok = False
    try:
        bounds_ok = 0 <= float(fields["预测下限"]) <= float(fields["预测上限"])
    except ValueError:
        pass
    filled = bounds_ok and all(
        fields[k] and fields[k] not in ("待填", "待定", "无")
        for k in ("依据", "负责人", "提醒方式", "停机线"))
    add("预测与停机线", filled,
        "prediction-log.md 已填且上下限自洽" if filled
        else "prediction-log.md 有空字段、占位或预测上下限不自洽")

    package, html = root / "delivery/package.zip", root / "build/index.html"
    ok, detail = False, "缺 delivery/package.zip（先打包再跑本检查）"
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
    add("终版交付包一致性", ok, detail)

    snapshots = []
    if reviews_dir.is_dir() and html.is_file():
        build_hash = hashlib.sha256(html.read_bytes()).hexdigest()
        for snap in sorted(reviews_dir.glob("snapshot-round*")):
            inner = snap / "index.html"
            if snap.is_dir() and inner.is_file() and \
                    hashlib.sha256(inner.read_bytes()).hexdigest() == build_hash:
                snapshots.append(snap.name)
    add("迭代快照", bool(snapshots),
        f"快照 {snapshots} 与终版一致" if snapshots
        else "缺与终版 HTML 摘要一致的 reviews/snapshot-round<N>/index.html")

    accept_text = read(root / "delivery/acceptance.md") or ""
    date_m = re.search(r"^确认日期[：:][ \t]*(\d{4}-\d{2}-\d{2})[ \t]*$", accept_text, re.M)
    from datetime import date as _date
    valid_day = False
    if date_m:
        try:
            valid_day = _date.fromisoformat(date_m.group(1)).isoformat() == date_m.group(1)
        except ValueError:
            pass
    confirmed = bool(re.search(r"^用户确认[：:][ \t]*已试收[ \t]*$", accept_text, re.M)
                     and valid_day)
    add("用户试收确认", confirmed,
        "delivery/acceptance.md 已记录用户试收" if confirmed
        else "缺 delivery/acceptance.md 的「用户确认：已试收」与确认日期（解包一致不等于用户试收）")

    pending = 0
    for name, ok, detail in items:
        print(f"{'READY' if ok else '待完成'} {name}：{detail}")
        pending += not ok
    print(f"pending={pending}")
    return 1 if pending else 0


if __name__ == "__main__":
    sys.exit(main())
