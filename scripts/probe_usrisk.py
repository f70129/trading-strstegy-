#!/usr/bin/env python3
"""探測 index.naaim.org embeddable 端點(number/table/chart)與其背後 API。"""
import re
import sys
import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; dashboard-bot/1.0)", "Accept": "*/*"}


def show(label, url, n=400):
    try:
        r = requests.get(url, headers=UA, timeout=40)
        t = r.content.decode("utf-8", "replace")
        print(f"\n[{label}] {r.status_code} ct={r.headers.get('Content-Type','')[:40]} len={len(r.content)}", file=sys.stderr)
        print(f"  head={t[:n]!r}", file=sys.stderr)
        if len(t) > n:
            print(f"  tail={t[-220:]!r}", file=sys.stderr)
        return t
    except Exception as e:
        print(f"\n[{label}] ERR {e}", file=sys.stderr)
        return ""


show("number", "https://index.naaim.org/embeddable/number")
tbl = show("table", "https://index.naaim.org/embeddable/table", n=700)
chart = show("chart", "https://index.naaim.org/embeddable/chart", n=500)

# chart 頁常把資料放 JS;找資料腳本或 API
for src in set(re.findall(r'(?:src|href)=["\']([^"\']+)["\']', (chart or "") + (tbl or ""))):
    if any(k in src.lower() for k in ("api", "data", ".json", ".csv", "chart", "exposure")):
        print(f"  asset={src}", file=sys.stderr)
for mobj in re.finditer(r'[\[\{][\d\.,\s\-\[\]"T:Z]{200,}', (chart or "") + (tbl or "")):
    print(f"  bignum={mobj.group(0)[:240]!r}", file=sys.stderr); break

# 常見 API 猜測
for u in ["https://index.naaim.org/api/exposure", "https://index.naaim.org/api/data",
          "https://index.naaim.org/data.json", "https://index.naaim.org/embeddable/data",
          "https://index.naaim.org/api/exposure-index", "https://index.naaim.org/exposure.json"]:
    show("try", u, n=160)
