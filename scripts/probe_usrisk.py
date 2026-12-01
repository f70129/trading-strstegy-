#!/usr/bin/env python3
"""深入找 NAAIM 曝險資料來源:admin-ajax action / 內嵌圖表資料 / 上傳檔。"""
import re
import sys
import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; dashboard-bot/1.0)", "Accept": "*/*"}

r = requests.get("https://naaim.org/programs/naaim-exposure-index/", headers=UA, timeout=45)
html = r.content.decode("utf-8", "replace")
print(f"page len={len(html)}", file=sys.stderr)

# admin-ajax actions / nonce
for pat in [r'action["\']?\s*[:=]\s*["\']([a-z0-9_\-]+)', r'nonce["\']?\s*[:=]\s*["\']([a-zA-Z0-9]+)',
            r'(admin-ajax\.php[^"\'\s]*)', r'(wp-content/uploads/[^"\'\s]+\.(?:csv|xlsx?|json|txt))',
            r'(wp-json/[^"\'\s]+)']:
    hits = re.findall(pat, html)
    if hits:
        print(f"  pat {pat[:30]} -> {list(dict.fromkeys(hits))[:8]}", file=sys.stderr)

# 找內嵌長數列(圖表資料)
for mobj in re.finditer(r'\[([\d\.\s,]{80,})\]', html):
    seg = mobj.group(1)[:160]
    print(f"  numarr={seg!r}", file=sys.stderr)

# 找含 exposure/chart/data 的 script 區段關鍵字
for kw in ["highcharts", "chart", "exposure_index", "naaim", "visualizer", "wpDataTable", "series"]:
    i = html.lower().find(kw)
    if i >= 0:
        print(f"  kw[{kw}]@{i}: {html[i:i+120]!r}", file=sys.stderr)

# visualizer / wpDataTables 外掛常見 REST
for u in [
    "https://naaim.org/wp-json/wp/v2/pages?search=exposure",
    "https://naaim.org/wp-admin/admin-ajax.php?action=get_data&chart=naaim",
]:
    try:
        rr = requests.get(u, headers=UA, timeout=30)
        print(f"  try {u} -> {rr.status_code} len={len(rr.content)} head={rr.text[:120]!r}", file=sys.stderr)
    except Exception as e:
        print(f"  try {u} ERR {e}", file=sys.stderr)
