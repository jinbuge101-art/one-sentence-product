#!/usr/bin/env python3
"""Scan a directory for secrets/internal identifiers before publishing.

Usage: python3 scripts/secret_scan.py <dir>
Exit 0 = no hits, 1 = hits or unreadable files, 2 = misuse (missing/not a dir,
or nothing scannable). Hits print path:line:rule only, never the matched value,
so the log itself is safe to share. This is a shape check, not proof of safety:
it cannot see split/encoded secrets or judge whether a hit is a real credential.
"""
import argparse
import re
import sys
from pathlib import Path

RULES = [
    ("openai-key", re.compile(r"(?<![A-Za-z0-9_-])sk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("github-token", re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("aws-key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("google-key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("slack-token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE" + r" KEY-----")),
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("bearer", re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{20,}")),
    ("credential-assign", re.compile(
        r"""(?i)["']?(?:password|passwd|secret|api[_-]?key|access[_-]?token)["']?\s*[:=]\s*"""
        r"""(?:"(?!(?:true|false|null|none)"\s*[,}])[^"]{4,}"|'(?!(?:true|false|null|none)'\s*[,}])[^']{4,}'"""
        r"""|(?!(?:true|false|null|none)\b)[^\s"',}]{4,})""")),
    ("internal-path", re.compile(r"/home/[a-z][a-z0-9_-]*/|~/workspace")),
    ("cookie-name", re.compile(r"\b(?:BDUSS|STOKEN)\b")),
]
SKIP_DIRS = {"__pycache__", ".git", "node_modules"}
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".zip", ".pdf",
                   ".mp4", ".mp3", ".woff", ".woff2", ".ico", ".pyc"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="要扫描的目录")
    root = parser.parse_args().directory
    if not root.is_dir():
        print(f"FAIL {root} 不是存在的目录，未扫描任何文件")
        return 2
    self_path = Path(__file__).resolve()
    scanned = hits = unreadable = 0
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.suffix.lower() in BINARY_SUFFIXES:
            continue
        if path.resolve() == self_path:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            print(f"UNREADABLE {path}（无法按 UTF-8 读取，未扫）")
            unreadable += 1
            continue
        scanned += 1
        for number, line in enumerate(text.splitlines(), 1):
            for name, pattern in RULES:
                if pattern.search(line):
                    print(f"{path}:{number}: {name}")
                    hits += 1
                    break
    print(f"scanned={scanned} hits={hits} unreadable={unreadable}")
    if scanned == 0:
        print("FAIL 没有可扫描的文本文件，不能据此宣称无秘密")
        return 2
    return 1 if hits or unreadable else 0


if __name__ == "__main__":
    sys.exit(main())
