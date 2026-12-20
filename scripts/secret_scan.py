#!/usr/bin/env python3
"""Scan a directory for secrets/internal identifiers before publishing.
Usage: python3 scripts/secret_scan.py <dir>  Exit 1 if hits."""
import re, sys
from pathlib import Path
PAT = re.compile(r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|BDUSS|STOKEN|/home/[a-z]+/|~/workspace|password\s*[:=]\s*\S+)", re.I)
hits=0
for f in Path(sys.argv[1]).rglob("*"):
    if f.is_file() and f.suffix in (".md",".py",".html",".txt",".json",".sh"):
        for i,line in enumerate(f.read_text(errors="ignore").splitlines(),1):
            if PAT.search(line) and "secret_scan" not in f.name:
                print(f"{f}:{i}: {line.strip()[:120]}"); hits+=1
print(f"hits={hits}"); sys.exit(1 if hits else 0)
