#!/usr/bin/env python3
"""Machine-checkable acceptance assertions for one-sentence-product SOP.
Usage: python3 scripts/check_product.py <product_dir> [--stage research|build|listing|all]
Exit 0 = all assertions pass; 1 = failures listed. Idempotent, read-only."""
import argparse, re, sys
from pathlib import Path

def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}")
    return ok

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("product"); ap.add_argument("--stage", default="all")
    a = ap.parse_args(); p = Path(a.product); ok = True
    if a.stage in ("research","all"):
        f = p/"research/claims.md"; t = f.read_text(errors="ignore") if f.exists() else ""
        rows = len(re.findall(r"^\| \d+", t, re.M))
        ok &= check("claims>=10", rows>=10, f"rows={rows}")
        ok &= check("has-unverified", "未证" in t)
        ok &= check("has-evidence-link", bool(re.search(r"https?://", t)))
    if a.stage in ("build","all"):
        f = p/"build/index.html"; t = f.read_text(errors="ignore") if f.exists() else ""
        ok &= check("html>10kb", len(t.encode())>10000, f"bytes={len(t.encode())}")
        ok &= check("html-no-external", not re.search(r'<script[^>]+src=|<link[^>]+href="http', t))
        ids = re.findall(r'data-claim-id="([^"]+)"', t)
        ok &= check("claim-ids-unique", len(ids)==len(set(ids)) and len(ids)>0, f"ids={len(ids)}")
    if a.stage in ("listing","all"):
        for name in ("listing/listing.md","listing/replies.md"):
            f=p/name; t=f.read_text(errors="ignore") if f.exists() else ""
            ok &= check(f"{name}-nonempty", len(t.strip())>0)
            bad = re.findall(r"免费送|保证|稳赚|包赚", t)
            ok &= check(f"{name}-no-banned", not bad, str(bad))
        f=p/"listing/compliance.md"; t=f.read_text(errors="ignore") if f.exists() else ""
        ok &= check("compliance-8-checked", len(re.findall(r"^- \[x\]", t, re.M))>=8)
    print("ALL PASS" if ok else "FAILURES ABOVE"); sys.exit(0 if ok else 1)
if __name__=="__main__": main()
