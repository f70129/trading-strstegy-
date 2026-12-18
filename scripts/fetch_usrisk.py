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
import statistics
import sys
from datetime import datetime, timedelta, timezone

import requests

OUT = os.path.join(os.path.dirname(__file__), "..", "usrisk.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; trading-strstegy/1.0)", "Accept": "*/*"}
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


def _fred_csv(series_id, cosd):
    # 無金鑰 graph CSV;限定起始日避免抓全歷史
    r = _get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={cosd}", tries=2, timeout=30)
    out = []
    for line in r.content.decode("utf-8", "replace").splitlines()[1:]:
        parts = line.split(",")
        if len(parts) < 2:
            continue
        d, v = parts[0].strip(), num(parts[1])
        if re.match(r"\d{4}-\d{2}-\d{2}", d) and v is not None:
            out.append((d, v))
    return out


def _fred_proxy(series_id, cosd):
    # 經由本站 Cloudflare /api/fred 代理(env 已含金鑰,host 與 graph CSV 不同、不受封鎖)
    url = f"https://trading-strstegy.pages.dev/api/fred?series_id={series_id}&observation_start={cosd}"
    data = _get(url, tries=2, timeout=30).json().get("observations", [])
    return [(o.get("date", ""), num(o.get("value"))) for o in data
            if re.match(r"\d{4}-\d{2}-\d{2}", o.get("date", "")) and num(o.get("value")) is not None]


def _fred_api(series_id, cosd):
    key = os.environ.get("FRED_API_KEY", "").strip()
    if not key:
        return []
    url = ("https://api.stlouisfed.org/fred/series/observations"
           f"?series_id={series_id}&api_key={key}&file_type=json&observation_start={cosd}&sort_order=asc")
    data = _get(url, tries=2, timeout=30).json().get("observations", [])
    return [(o.get("date", ""), num(o.get("value"))) for o in data
            if re.match(r"\d{4}-\d{2}-\d{2}", o.get("date", "")) and num(o.get("value")) is not None]


def _fred_series(series_id, years=3):
    cosd = (datetime.now(timezone.utc) - timedelta(days=365 * years)).strftime("%Y-%m-%d")
    pairs, errs = [], []
    for name, fn in (("proxy", _fred_proxy), ("api", _fred_api), ("csv", _fred_csv)):  # proxy 先(CSV host 常對機房IP逾時)
        try:
            pairs = fn(series_id, cosd)
            if pairs:
                print(f"[usrisk] {series_id} via {name}", file=sys.stderr)
                break
        except Exception as e:
            errs.append(f"{name}: {e}")
            print(f"[usrisk] {series_id} {name} failed: {e}", file=sys.stderr)
    pairs.sort(key=lambda x: x[0])
    if not pairs:
        raise ValueError(f"{series_id} unavailable ({' | '.join(errs)}; 需 FRED_API_KEY)")
    return pairs


def fetch_fred(series_id, source, decimals=2, keep=520, years=3):
    pairs = _fred_series(series_id, years)
    rows = [{"date": d, "v": round(v, decimals)} for d, v in pairs][-keep:]
    print(f"[usrisk] {series_id} {len(rows)} rows; latest {rows[-1]}")
    return {"source": source, "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "data": rows}


# ── 五大週期(模型估計)────────────────────────────────────────────────
# 以 (相對位階 z 分數的正負) × (近期斜率的正負) 定位四象限:
#   z<0 & slope↑ → 谷底回升(復甦) ; z≥0 & slope↑ → 擴張(過熱)
#   z≥0 & slope↓ → 見頂趨緩       ; z<0 & slope↓ → 下行探底
# 位置% 以 0/100 為週期谷底。資料取自 FRED,僅供參考。
CYCLE_DEFS = [
    ("kitchin", "基欽庫存週期", "INDPRO",        False, "工業生產指數", "約 3–4 年", 5),
    ("juglar",  "朱格拉設備週期", "NEWORDER",     False, "核心資本財新訂單(設備投資)", "約 7–11 年", 7),
    ("usd",     "美元資金週期", "DTWEXBGS",       False, "廣義美元指數(全球美元流動性)", "約 15 年", 7),
    ("credit",  "信用週期",     "BAMLH0A0HYM2",   True,  "高收益債利差(反向:利差↑=信用收緊)", "約 3–5 年", 7),
]
PHASES = {
    "rec": ("谷底回升(復甦)", 12.5),
    "exp": ("擴張(過熱)", 37.5),
    "top": ("見頂趨緩", 62.5),
    "dn":  ("下行探底", 87.5),
}


def _cycle_phase(vals, invert):
    n = len(vals)
    mean = statistics.fmean(vals)
    std = statistics.pstdev(vals) or 1.0
    z = (vals[-1] - mean) / std
    look = max(3, n // 8)
    slope = vals[-1] - (vals[-look - 1] if n > look else vals[0])
    if invert:
        z, slope = -z, -slope
    up = slope >= 0
    if z < 0 and up:
        key = "rec"
    elif z >= 0 and up:
        key = "exp"
    elif z >= 0 and not up:
        key = "top"
    else:
        key = "dn"
    label, pos = PHASES[key]
    return {"phase": label, "pos": pos, "z": round(z, 2),
            "slope": "up" if up else "down"}


def fetch_cycles():
    items = []
    for key, name, sid, invert, desc, span, yrs in CYCLE_DEFS:
        try:
            pairs = _fred_series(sid, years=yrs)
            vals = [v for _, v in pairs]
            if len(vals) < 12:
                raise ValueError("資料點不足")
            ph = _cycle_phase(vals, invert)
            spark = [round(v, 2) for v in vals[-24:]]
            items.append({"key": key, "name": name, "series": sid, "desc": desc,
                          "span": span, "latest": round(vals[-1], 2),
                          "latestDate": pairs[-1][0], **ph, "spark": spark})
            print(f"[usrisk] cycle {key} {ph['phase']} z={ph['z']} slope={ph['slope']}")
        except Exception as e:
            print(f"[usrisk] cycle {key} FAILED: {e}", file=sys.stderr)
    # 康波長週期(50–60 年):非短期資料可估,給定性模型判讀
    items.append({
        "key": "kondratiev", "name": "康波長週期", "series": "", "desc": "AI·能源轉型等新技術長波擴散",
        "span": "約 50–60 年", "latest": None, "latestDate": None,
        "phase": "復甦期(第六波:AI·能源轉型啟動)", "pos": 18.0, "z": None, "slope": "up",
        "spark": [], "qualitative": True,
    })
    if not items:
        raise ValueError("no cycles")
    return {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "note": "模型估計(FRED 資料,位階 z×斜率四象限),僅供參考",
            "items": items}


def fetch_hyoas():
    return fetch_fred("BAMLH0A0HYM2", "ICE BofA US HY OAS (FRED)")


def fetch_ust10y():
    return fetch_fred("DGS10", "US 10Y Treasury Yield (FRED DGS10)")


def fetch_curve():
    return fetch_fred("T10Y2Y", "US 10Y-2Y Treasury Spread (FRED T10Y2Y)")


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
    for key, fn in (("hyoas", fetch_hyoas), ("ust10y", fetch_ust10y), ("curve", fetch_curve),
                    ("cot", fetch_cot), ("cycles", fetch_cycles)):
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
    print(f"[usrisk] wrote keys: {[k for k in payload if k not in ('updated','note')]}")


if __name__ == "__main__":
    main()
