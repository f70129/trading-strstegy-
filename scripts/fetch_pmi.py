#!/usr/bin/env python3
"""抓中經院(CIER)台灣製造業 PMI 細項指標(經濟轉折追蹤),寫入 pmi.json:
  製造業PMI、新增訂單、新增出口訂單、未完成訂單、客戶存貨、半年展望(近 13 個月)。
來源:中華經濟研究院官網「台灣製造業 PMI」歷史資料 xlsx(季節調整);檔名含月份路徑,
      故每次先解析頁面取得當月連結。抓取失敗時保留既有檔案,不整檔覆蓋。
"""
import io
import os
import re
import sys
from datetime import datetime, timezone

import openpyxl
import requests

OUT = os.path.join(os.path.dirname(__file__), "..", "pmi.json")
PAGE = "https://www.cier.edu.tw/en/eco_cat/pmi-en/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,*/*"}
SHEET = "Taiwan Manufacturing PMI"
KEEP = 13  # 近 ~1 年(含半年視窗)

# 欲擷取的欄位:正規化後的英文表頭 → (key, 中文名)。順序即顯示順序。
WANTED = [
    ("taiwanmanufacturingpmi", "pmi", "製造業PMI"),
    ("neworders", "newOrders", "新增訂單"),
    ("newexportorders", "newExport", "新增出口訂單"),
    ("backlogoforders", "backlog", "未完成訂單"),
    ("customersinventories", "custInv", "客戶存貨"),
    ("futureoutlooks", "outlook", "半年展望"),
]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def num(x):
    try:
        v = float(str(x).strip().replace(",", ""))
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def _get(url, tries=3, timeout=60):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception as e:
            last = e
            print(f"[pmi] retry {i+1}/{tries} {url.split('?')[0]}: {e}", file=sys.stderr)
    raise last


def _xlsx_url():
    html = _get(PAGE, timeout=45).text
    files = re.findall(r'https?://[^"\'\s]+\.xlsx', html, re.I)
    sa = [f for f in files if "season" in f.lower() and "unadj" not in f.lower()]
    url = (sa or files)[0] if (sa or files) else None
    if not url:
        raise ValueError("CIER 頁面找不到 PMI xlsx 連結")
    return url


def fetch():
    url = _xlsx_url()
    print(f"[pmi] xlsx: {url}", file=sys.stderr)
    content = _get(url, timeout=60).content
    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    ws = wb[SHEET] if SHEET in wb.sheetnames else wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))

    # 找表頭列(含 'New Orders' 等)與各欄索引
    hdr_i = next((i for i, r in enumerate(rows[:6])
                  if any(norm(c) == "neworders" for c in r)), 1)
    header = rows[hdr_i]
    colmap = {}
    for ci, cell in enumerate(header):
        n = norm(cell)
        for want_n, key, _zh in WANTED:
            if n == want_n:
                colmap[key] = ci
    missing = [z for wn, k, z in WANTED if k not in colmap]
    if missing:
        raise ValueError(f"xlsx 缺少欄位:{missing};表頭={header}")

    recs = []
    for r in rows[hdr_i + 1:]:
        d = r[0]
        if isinstance(d, datetime):
            ym = d.strftime("%Y-%m")
        elif isinstance(d, str) and re.match(r"\d{4}[-/]\d{1,2}", d.strip()):
            p = re.split(r"[-/]", d.strip())
            ym = f"{p[0]}-{int(p[1]):02d}"
        else:
            continue
        row = {"date": ym}
        ok = False
        for _wn, key, _zh in WANTED:
            v = num(r[colmap[key]])
            row[key] = v
            if key == "pmi" and v is not None:
                ok = True
        if ok:
            recs.append(row)

    if not recs:
        raise ValueError("未解析到任何 PMI 資料列")
    recs = recs[-KEEP:]
    months = [x["date"] for x in recs]
    series = [{"key": key, "name": zh,
               "vals": [x.get(key) for x in recs]}
              for _wn, key, zh in WANTED]
    payload = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source": "中華經濟研究院 台灣製造業 PMI(季節調整)",
        "sourceUrl": "https://www.cier.edu.tw/eco_cat/pmi-tw",
        "note": "製造業PMI/新增訂單/生產/人力為季調;其餘為未季調。>50 擴張、<50 緊縮。",
        "months": months,
        "series": series,
    }
    last = recs[-1]
    print(f"[pmi] latest {last['date']} PMI={last['pmi']} 新增訂單={last['newOrders']} "
          f"出口訂單={last['newExport']} 未完成={last['backlog']} 客戶存貨={last['custInv']} 半年展望={last['outlook']}")
    return payload


def main():
    try:
        payload = fetch()
    except Exception as e:
        print(f"[pmi] FAILED: {e}", file=sys.stderr)
        sys.exit(1)
    import json
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"[pmi] wrote {OUT} ({len(payload['months'])} months)")


if __name__ == "__main__":
    main()
