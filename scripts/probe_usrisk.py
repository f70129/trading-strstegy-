#!/usr/bin/env python3
"""檢視 NAAIM 頁面(id 166)內容與可能的圖表資料端點。"""
import re
import sys
import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; dashboard-bot/1.0)", "Accept": "*/*"}


def g(url, timeout=40):
    r = requests.get(url, headers=UA, timeout=timeout)
    return r.status_code, r.content.decode("utf-8", "replace")


# 頁面 166 完整內容
st, txt = g("https://naaim.org/wp-json/wp/v2/pages/166?_fields=content,title,modified")
print(f"[page166] {st} len={len(txt)}", file=sys.stderr)
# 找數列、日期、csv/json 連結、chart 關鍵字
for mobj in re.finditer(r'\[([\d\.\s,\-]{100,})\]', txt):
    print(f"  numarr={mobj.group(1)[:200]!r}", file=sys.stderr)
for pat in [r'(https?:\\?/\\?/[^"\'\s]+\.(?:csv|json|xlsx?))',
            r'(wp-content\\?/uploads[^"\'\s]+)',
            r'("[^"]*exposure[^"]*")',
            r'(data-[a-z\-]*(?:src|url|csv|json)[^"\'\s]*)']:
    hits = re.findall(pat, txt, re.I)
    if hits:
        print(f"  pat {pat[:24]} -> {list(dict.fromkeys(hits))[:6]}", file=sys.stderr)
# chart / 最近讀數文字
for kw in ["chart", "exposure index was", "most recent", "reported", "visualizer", "bricks"]:
    i = txt.lower().find(kw)
    if i >= 0:
        print(f"  kw[{kw}]: {txt[i:i+160]!r}", file=sys.stderr)

# 嘗試 Bricks 常見圖表資料來源與上傳目錄清單
for u in [
    "https://naaim.org/wp-content/uploads/visualizer/",
    "https://naaim.org/?page_id=166&chart_data=1",
    "https://naaim.org/wp-admin/admin-ajax.php?action=bricks_get_chart_data",
]:
    try:
        s, t = g(u, 25)
        print(f"  try {u} -> {s} head={t[:100]!r}", file=sys.stderr)
    except Exception as e:
        print(f"  try {u} ERR {e}", file=sys.stderr)
