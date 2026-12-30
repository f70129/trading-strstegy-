#!/usr/bin/env python3
"""抓『散戶投資信心風向球』= 證券劃撥存款月底餘額(中央銀行),寫入 scd.json。
來源:政府資料開放平臺 #10749「證券劃撥存款」(央行,月更新,CSV,免金鑰)。
CSV 以逗號同時作欄位與千分位分隔(如 37,573),故月底餘額固定取前兩個數字 token 重組;
月增減由相鄰月餘額自行計算(避免拆欄歧義)。抓取失敗時保留既有檔案。
"""
import csv
import io
import json
import os
import re
import sys
from datetime import datetime, timezone

import requests

OUT = os.path.join(os.path.dirname(__file__), "..", "scd.json")
META = "https://data.gov.tw/api/v2/rest/dataset/10749"
UA = {"User-Agent": "Mozilla/5.0 (compatible; trading-strstegy/1.0)", "Accept": "*/*"}
KEEP = 13  # 近 ~1 年(含整年視窗)


def _get(url, tries=3, timeout=60):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception as e:
            last = e
            print(f"[scd] retry {i+1}/{tries} {url.split('?')[0]}: {e}", file=sys.stderr)
    raise last


def _iter_urls(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _iter_urls(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_urls(v)
    elif isinstance(obj, str) and obj.startswith("http"):
        yield obj


def _csv_url():
    meta = _get(META, timeout=45).json()
    res = meta.get("result", meta)
    for d in (res.get("distribution") or res.get("distributions") or []):
        u = d.get("resourceDownloadUrl") or d.get("downloadUrl") or d.get("url")
        if u and u.lower().endswith(".csv"):
            return u
    for u in _iter_urls(meta):
        if u.lower().endswith(".csv"):
            return u
    raise ValueError("找不到 #10749 CSV 下載連結")


def _roc_to_ym(s):
    m = re.match(r"^\s*(\d{2,3})/(\d{1,2})\s*$", s)
    if not m:
        return None
    return f"{int(m.group(1)) + 1911}-{int(m.group(2)):02d}"


def fetch():
    url = _csv_url()
    print(f"[scd] csv: {url}", file=sys.stderr)
    raw = _get(url, timeout=60).content
    text = None
    for enc in ("utf-8-sig", "utf-8", "big5", "cp950"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = raw.decode("utf-8", "replace")

    recs = []
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 3:
            continue
        ym = _roc_to_ym(row[0])
        if not ym:
            continue
        # 月底餘額(億元):固定為前兩個數字 token 重組(數值恆 ≥1000 → 兩段)
        a, b = row[1].strip(), row[2].strip()
        if not re.match(r"^-?\d+$", a) or not re.match(r"^\d{1,3}$", b):
            continue
        try:
            bal = int(f"{a}{b.zfill(3)}")
        except ValueError:
            continue
        recs.append({"date": ym, "bal": bal})

    if not recs:
        raise ValueError("未解析到任何證券劃撥存款餘額")
    recs.sort(key=lambda x: x["date"])
    recs = recs[-KEEP:]
    last = recs[-1]
    prev = recs[-2] if len(recs) > 1 else None
    chg = (last["bal"] - prev["bal"]) if prev else None
    payload = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source": "中央銀行 證券劃撥存款 (data.gov.tw #10749)",
        "sourceUrl": "https://data.gov.tw/dataset/10749",
        "unit": "億元",
        "note": "證券劃撥存款月底餘額,投資人擺在交割帳戶準備買股的現金,俗稱散戶信心風向球;餘額增=資金進場/信心回升,減=信心轉弱。",
        "months": [r["date"] for r in recs],
        "balance": [r["bal"] for r in recs],
    }
    print(f"[scd] latest {last['date']} 餘額 {last['bal']}億 ({last['bal']/10000:.2f}兆)"
          f"{'' if chg is None else f',月增減 {chg:+d}億'}")
    return payload


def main():
    try:
        payload = fetch()
    except Exception as e:
        print(f"[scd] FAILED: {e}", file=sys.stderr)
        sys.exit(1)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"[scd] wrote {OUT} ({len(payload['months'])} months)")


if __name__ == "__main__":
    main()
