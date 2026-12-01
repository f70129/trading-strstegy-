#!/usr/bin/env python3
"""最後一次:在 NAAIM 頁面原始 HTML 找圖表資料(Highcharts/Date.UTC/nested array/資料腳本)。"""
import re
import sys
import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; dashboard-bot/1.0)", "Accept": "*/*"}
html = requests.get("https://naaim.org/programs/naaim-exposure-index/", headers=UA, timeout=45).content.decode("utf-8", "replace")
print(f"len={len(html)}", file=sys.stderr)

for kw in ["Date.UTC", "highcharts", "Highcharts", "chartData", "wpdt", "amcharts", "canvasjs", "google.visualization", "plotly", "[["]:
    i = html.find(kw)
    print(f"  kw[{kw}] @ {i}" + (f" :: {html[i:i+140]!r}" if i >= 0 else ""), file=sys.stderr)

# 腳本檔(可能含資料)
for s in re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', html):
    if any(k in s.lower() for k in ("chart", "naaim", "expos", "data", "visual")):
        print(f"  script_src={s}", file=sys.stderr)

# iframe / img 圖表
for tag in re.findall(r'<(?:iframe|img)[^>]+(?:src)=["\']([^"\']+)["\']', html):
    if any(k in tag.lower() for k in ("chart", "naaim", "expos", "graph")):
        print(f"  media={tag}", file=sys.stderr)

# 任何連續 >=200 字的數字/逗號/括號片段(含巢狀)
for mobj in re.finditer(r'[\[\{][\d\.,\s\-\[\]]{200,}', html):
    print(f"  bignum={mobj.group(0)[:220]!r}", file=sys.stderr)
    break

# 近期讀數文字(頁面可能寫出最新值)
for m in re.finditer(r'([\d]{1,3}(?:\.\d+)?)\s*%?[^\d]{0,30}(?:exposure|NAAIM|reading|reported)', html, re.I):
    print(f"  textval={m.group(0)[:80]!r}", file=sys.stderr)
