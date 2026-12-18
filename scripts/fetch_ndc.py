#!/usr/bin/env python3
"""抓國發會『景氣指標及燈號』(台灣經濟轉折追蹤),寫入 ndc.json:
  - 景氣對策信號:綜合分數 + 燈號(紅/黃紅/綠/黃藍/藍)
  - 領先指標綜合指數、同時指標綜合指數
資料來源:政府資料開放平臺 data.gov.tw 資料集 #6099(ZIP,免金鑰,每月更新)。
抓取失敗時保留既有檔案,不整檔覆蓋。
"""
import csv
import io
import json
import os
import sys
import zipfile
from datetime import datetime, timezone

import requests

OUT = os.path.join(os.path.dirname(__file__), "..", "ndc.json")
META = "https://data.gov.tw/api/v2/rest/dataset/6099"
UA = {"User-Agent": "Mozilla/5.0 (compatible; trading-strstegy/1.0)", "Accept": "*/*"}
CSV_NAME = "景氣指標與燈號.csv"
KEEP = 15  # 近 ~15 個月(含 1 年視窗)

# 燈號文字 → 顏色/說明(國發會分數帶:藍9-16 黃藍17-22 綠23-31 黃紅32-37 紅38-45)
LIGHT_MAP = {
    "紅":   {"color": "#e4393c", "label": "紅燈",   "desc": "景氣熱絡"},
    "黃紅": {"color": "#f2a73b", "label": "黃紅燈", "desc": "注意(轉熱)"},
    "綠":   {"color": "#2aa876", "label": "綠燈",   "desc": "景氣穩定"},
    "黃藍": {"color": "#5fa8d3", "label": "黃藍燈", "desc": "注意(轉弱)"},
    "藍":   {"color": "#2f6fb0", "label": "藍燈",   "desc": "景氣低迷"},
}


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
            print(f"[ndc] retry {i+1}/{tries} {url.split('?')[0]}: {e}", file=sys.stderr)
    raise last


def _download_url():
    """從 data.gov.tw metadata 取得最新 ZIP 下載連結。"""
    meta = _get(META, timeout=45).json()
    # metadata 結構:result.distribution[].resourceDownloadUrl
    res = meta.get("result", meta)
    dists = res.get("distribution") or res.get("distributions") or []
    for d in dists:
        u = d.get("resourceDownloadUrl") or d.get("downloadUrl") or d.get("url")
        if u and ("Download.ashx" in u or u.lower().endswith(".zip")):
            return u
    # 後備:掃描整包 JSON 找 Download.ashx
    for u in _iter_urls(meta):
        if "Download.ashx" in u:
            return u
    raise ValueError("找不到 6099 ZIP 下載連結")


def _iter_urls(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _iter_urls(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_urls(v)
    elif isinstance(obj, str) and obj.startswith("http"):
        yield obj


def _read_csv_from_zip(zbytes):
    zf = zipfile.ZipFile(io.BytesIO(zbytes))
    # 需精確比對檔名(避免誤抓 schema-景氣指標與燈號.csv 綱要檔)
    name = next((n for n in zf.namelist() if n.split("/")[-1] == CSV_NAME), None)
    if not name:
        name = next((n for n in zf.namelist()
                     if CSV_NAME in n and not n.split("/")[-1].startswith("schema")), None)
    if not name:
        raise ValueError(f"ZIP 內找不到 {CSV_NAME};內容:{zf.namelist()}")
    raw = zf.read(name)
    for enc in ("utf-8-sig", "utf-8", "big5", "cp950"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def fetch():
    url = _download_url()
    print(f"[ndc] zip url: {url}", file=sys.stderr)
    zbytes = _get(url, timeout=60).content
    text = _read_csv_from_zip(zbytes)
    rows = list(csv.reader(io.StringIO(text)))
    header = rows[0]
    idx = {h.strip(): i for i, h in enumerate(header)}

    def col(row, key):
        i = idx.get(key)
        return row[i].strip() if i is not None and i < len(row) else ""

    lead_k = "領先指標綜合指數"
    coin_k = "同時指標綜合指數"
    score_k = "景氣對策信號綜合分數"
    light_k = "景氣對策信號"

    lights, leading, coincident = [], [], []
    for row in rows[1:]:
        d = col(row, "Date")
        if len(d) != 6 or not d.isdigit():
            continue
        ym = f"{d[:4]}-{d[4:6]}"
        sc = num(col(row, score_k))
        lt = col(row, light_k)
        if sc is not None and lt and lt != "-":
            lights.append({"date": ym, "score": int(round(sc)), "light": lt})
        lv = num(col(row, lead_k))
        if lv is not None:
            leading.append({"date": ym, "v": round(lv, 2)})
        cv = num(col(row, coin_k))
        if cv is not None:
            coincident.append({"date": ym, "v": round(cv, 2)})

    if not lights:
        raise ValueError("未解析到任何景氣對策信號資料")

    lights = lights[-KEEP:]
    leading = leading[-KEEP:]
    coincident = coincident[-KEEP:]
    last = lights[-1]
    lm = LIGHT_MAP.get(last["light"], {"color": "#888", "label": last["light"], "desc": ""})

    payload = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source": "國發會 景氣指標及燈號 (data.gov.tw #6099)",
        "lightMap": LIGHT_MAP,
        "latest": {
            "date": last["date"], "score": last["score"], "light": last["light"],
            "color": lm["color"], "label": lm["label"], "desc": lm["desc"],
            "leading": leading[-1]["v"] if leading else None,
            "coincident": coincident[-1]["v"] if coincident else None,
        },
        "lights": lights,
        "leading": leading,
        "coincident": coincident,
    }
    print(f"[ndc] latest {last['date']} 分數{last['score']} {last['light']}燈 "
          f"領先{payload['latest']['leading']} 同時{payload['latest']['coincident']}")
    return payload


def main():
    try:
        payload = fetch()
    except Exception as e:
        print(f"[ndc] FAILED: {e}", file=sys.stderr)
        sys.exit(1)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"[ndc] wrote {OUT} ({len(payload['lights'])} months)")


if __name__ == "__main__":
    main()
