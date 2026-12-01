#!/usr/bin/env python3
"""抓更即時的美股槓桿/風險替代指標,寫入 usrisk.json:
  - HY OAS: ICE BofA 美國高收益債信用利差(FRED 公開 CSV,免金鑰,每日)
  - NAAIM : 主動型經理人股票曝險指數(index.naaim.org 表格,每週)
部分來源失敗時保留既有資料,不整檔覆蓋。
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import requests

OUT = os.path.join(os.path.dirname(__file__), "..", "usrisk.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; trading-strstegy/1.0)", "Accept": "*/*"}
FRED_CSV_BASE = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2"
NAAIM_TABLE = "https://index.naaim.org/embeddable/table"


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
            print(f"[usrisk] retry {i+1}/{tries} {url.split('?')[0]}: {e}", file=sys.stderr)
    raise last


def _hyoas_from_csv(cosd):
    # 無金鑰 graph CSV;限定起始日避免抓全歷史
    r = _get(f"{FRED_CSV_BASE}&cosd={cosd}", tries=2, timeout=30)
    rows = []
    for line in r.content.decode("utf-8", "replace").splitlines()[1:]:
        parts = line.split(",")
        if len(parts) < 2:
            continue
        d, v = parts[0].strip(), num(parts[1])
        if re.match(r"\d{4}-\d{2}-\d{2}", d) and v is not None:
            rows.append({"date": d, "v": round(v, 2)})
    return rows


def _hyoas_from_proxy(cosd):
    # 經由本站 Cloudflare /api/fred 代理(其 env 已含 FRED 金鑰,host 與 graph CSV 不同、不受封鎖)
    url = f"https://trading-strstegy.pages.dev/api/fred?series_id=BAMLH0A0HYM2&observation_start={cosd}"
    data = _get(url, tries=2, timeout=30).json().get("observations", [])
    rows = []
    for o in data:
        v = num(o.get("value"))
        d = o.get("date", "")
        if re.match(r"\d{4}-\d{2}-\d{2}", d) and v is not None:
            rows.append({"date": d, "v": round(v, 2)})
    return rows


def _hyoas_from_api(cosd):
    # FRED 官方 API(需免費金鑰,較穩);host 與 graph CSV 不同
    key = os.environ.get("FRED_API_KEY", "").strip()
    if not key:
        return []
    url = ("https://api.stlouisfed.org/fred/series/observations"
           f"?series_id=BAMLH0A0HYM2&api_key={key}&file_type=json"
           f"&observation_start={cosd}&sort_order=asc")
    data = _get(url, tries=2, timeout=30).json().get("observations", [])
    rows = []
    for o in data:
        v = num(o.get("value"))
        d = o.get("date", "")
        if re.match(r"\d{4}-\d{2}-\d{2}", d) and v is not None:
            rows.append({"date": d, "v": round(v, 2)})
    return rows


def fetch_hyoas():
    cosd = (datetime.now(timezone.utc) - timedelta(days=365 * 3)).strftime("%Y-%m-%d")
    rows, errs = [], []
    for name, fn in (("csv", _hyoas_from_csv), ("proxy", _hyoas_from_proxy), ("api", _hyoas_from_api)):
        try:
            rows = fn(cosd)
            if rows:
                print(f"[usrisk] HY OAS via {name}", file=sys.stderr)
                break
        except Exception as e:
            errs.append(f"{name}: {e}")
            print(f"[usrisk] HY OAS {name} failed: {e}", file=sys.stderr)
    rows.sort(key=lambda x: x["date"])
    if not rows:
        raise ValueError("HY OAS unavailable (" + " | ".join(errs) + "; 設定 FRED_API_KEY secret 可增穩定度)")
    rows = rows[-520:]  # 約 2 年日資料
    print(f"[usrisk] HY OAS {len(rows)} rows; latest {rows[-1]}")
    return {"source": "ICE BofA US High Yield OAS (FRED BAMLH0A0HYM2)",
            "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "data": rows}


def fetch_naaim():
    r = _get(NAAIM_TABLE)
    html = r.content.decode("utf-8", "replace")
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(cells) < 2:
            continue
        m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", cells[0])  # MM/DD/YYYY
        v = num(cells[1])
        if not m or v is None:
            continue
        d = f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
        rows.append({"date": d, "v": round(v, 2)})
    uniq = {x["date"]: x for x in rows}
    rows = sorted(uniq.values(), key=lambda x: x["date"])
    if not rows:
        raise ValueError("NAAIM parsed 0 rows")
    rows = rows[-156:]  # 約 3 年週資料
    print(f"[usrisk] NAAIM {len(rows)} rows; latest {rows[-1]}")
    return {"source": "NAAIM Exposure Index (index.naaim.org)",
            "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "data": rows}


def main():
    try:
        with open(OUT, encoding="utf-8") as f:
            payload = json.load(f)
    except Exception:
        payload = {}

    ok = 0
    for key, fn in (("hyoas", fetch_hyoas), ("naaim", fetch_naaim)):
        try:
            payload[key] = fn()
            ok += 1
        except Exception as e:
            print(f"[usrisk] {key} FAILED: {e}", file=sys.stderr)

    if ok == 0:
        print("[usrisk] both sources failed; leaving file untouched", file=sys.stderr)
        sys.exit(1)

    payload["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"[usrisk] wrote (hyoas={'hyoas' in payload}, naaim={'naaim' in payload})")


if __name__ == "__main__":
    main()
