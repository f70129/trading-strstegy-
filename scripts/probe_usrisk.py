#!/usr/bin/env python3
"""擷取 index.naaim.org/embeddable/table 的表頭與前幾列,確定欄位對應。"""
import re
import sys
import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; dashboard-bot/1.0)", "Accept": "*/*"}
html = requests.get("https://index.naaim.org/embeddable/table", headers=UA, timeout=40).content.decode("utf-8", "replace")
print(f"len={len(html)}", file=sys.stderr)

def cells(row):
    return [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', row, re.S)]

ths = re.findall(r'<thead.*?</thead>', html, re.S)
if ths:
    print(f"HEADER={cells(ths[0])}", file=sys.stderr)
rows = re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S)
print(f"total <tr>={len(rows)}", file=sys.stderr)
shown = 0
for r in rows:
    c = cells(r)
    if c and re.search(r'\d', c[0]):   # 資料列(首格含數字/日期)
        print(f"  row={c}", file=sys.stderr)
        shown += 1
        if shown >= 3:
            break
# 最後一列
for r in reversed(rows):
    c = cells(r)
    if c and re.search(r'\d', c[0]):
        print(f"  lastrow={c}", file=sys.stderr)
        break
