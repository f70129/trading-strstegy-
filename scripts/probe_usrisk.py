#!/usr/bin/env python3
"""探測 (1) FRED 公開 CSV(免金鑰)HY OAS (2) NAAIM 曝險指數來源。"""
import re
import sys
import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; dashboard-bot/1.0)", "Accept": "*/*"}


def show(label, url, n=320):
    try:
        r = requests.get(url, headers=UA, timeout=45)
        txt = r.content.decode("utf-8", "replace")
        print(f"\n[{label}] {r.status_code} ct={r.headers.get('Content-Type','')[:40]} len={len(r.content)}", file=sys.stderr)
        print(f"  head={txt[:n]!r}", file=sys.stderr)
        print(f"  tail={txt[-200:]!r}", file=sys.stderr)
        return txt
    except Exception as ex:
        print(f"\n[{label}] ERR {ex}", file=sys.stderr)
        return ""


# (1) FRED 公開 CSV(無金鑰)
show("fred_hyoas_csv", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2&cosd=2025-09-01")

# (2) NAAIM 來源候選
html = show("naaim_page", "https://naaim.org/programs/naaim-exposure-index/", n=500)
# 頁面中找資料/下載連結
if html:
    for m in re.findall(r'https?://[^\s"\'<>]+\.(?:csv|xlsx?|json)', html)[:10]:
        print(f"  naaim_link={m}", file=sys.stderr)
    # 找 "NAAIM" 數字或 data 片段
    i = html.lower().find("exposure")
    if i >= 0:
        print(f"  naaim_snip={html[i:i+300]!r}", file=sys.stderr)

for u in [
    "https://naaim.org/wp-content/uploads/data/naaim-exposure-index.csv",
    "https://naaim.org/wp-json/",
    "https://naaim.org/wp-admin/admin-ajax.php?action=naaim_exposure",
]:
    show("naaim_try", u, n=200)
