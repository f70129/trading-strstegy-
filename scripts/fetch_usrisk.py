#!/usr/bin/env python3
"""抓更即時的美股槓桿/風險替代指標,寫入 usrisk.json:
  - HY OAS: ICE BofA 美國高收益債信用利差(FRED 公開 CSV,免金鑰,每日)
  - COT   : CFTC E-MINI S&P 500 期貨 槓桿基金/資產經理人 淨部位(免金鑰,每週)
部分來源失敗時保留既有資料,不整檔覆蓋。
註:NAAIM 曝險指數自 2026/8 轉付費,免費資料停更,故改用 CFTC COT。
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
COT_URL = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"  # CFTC TFF 期貨
COT_SP500_CODE = "13874A"  # E-MINI S&P 500 - CME


def num(x):
    try:
        v = float(str(x).strip().replace(",", ""))
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def _get(url, tries=3, timeout=60, params=None):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, params=params)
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


def fetch_cot():
    # CFTC TFF:E-MINI S&P 500 期貨 槓桿基金(hedge funds)/資產經理人 淨部位(每週)
    r = _get(COT_URL, timeout=45, params={
        "$where": f"cftc_contract_market_code='{COT_SP500_CODE}'",
        "$order": "report_date_as_yyyy_mm_dd DESC",
        "$limit": 220,
    })
    data = r.json()
    rows = []
    for d in data:
        dt = (d.get("report_date_as_yyyy_mm_dd") or "")[:10]
        oi = num(d.get("open_interest_all"))
        ll, ls = num(d.get("lev_money_positions_long")), num(d.get("lev_money_positions_short"))
        al, ash = num(d.get("asset_mgr_positions_long")), num(d.get("asset_mgr_positions_short"))
        if not re.match(r"\d{4}-\d{2}-\d{2}", dt) or not oi or ll is None or ls is None:
            continue
        lev_net = int(ll - ls)
        am_net = int((al or 0) - (ash or 0))
        rows.append({"date": dt, "levNet": lev_net, "amNet": am_net,
                     "levPct": round(lev_net / oi * 100, 1), "amPct": round(am_net / oi * 100, 1),
                     "oi": int(oi)})
    uniq = {x["date"]: x for x in rows}
    rows = sorted(uniq.values(), key=lambda x: x["date"])[-160:]  # 約 3 年週資料
    if not rows:
        raise ValueError("COT parsed 0 rows")
    print(f"[usrisk] COT {len(rows)} rows; latest {rows[-1]}")
    return {"source": "CFTC TFF E-MINI S&P 500 期貨(publicreporting.cftc.gov)",
            "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "data": rows}


def main():
    try:
        with open(OUT, encoding="utf-8") as f:
            payload = json.load(f)
    except Exception:
        payload = {}

    ok = 0
    for key, fn in (("hyoas", fetch_hyoas), ("cot", fetch_cot)):
        try:
            payload[key] = fn()
            ok += 1
        except Exception as e:
            print(f"[usrisk] {key} FAILED: {e}", file=sys.stderr)

    if ok == 0:
        print("[usrisk] both sources failed; leaving file untouched", file=sys.stderr)
        sys.exit(1)
    payload.pop("naaim", None)  # NAAIM 轉付費,移除舊欄位

    payload["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"[usrisk] wrote (hyoas={'hyoas' in payload}, cot={'cot' in payload})")


if __name__ == "__main__":
    main()
