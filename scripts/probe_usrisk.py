#!/usr/bin/env python3
"""探測 CFTC TFF(gpe5-46if)API:找 E-MINI S&P 500 市場名稱與槓桿基金欄位。"""
import json, sys, requests
UA={"User-Agent":"Mozilla/5.0","Accept":"application/json"}
BASE="https://publicreporting.cftc.gov/resource/gpe5-46if.json"

# 1) 欄位名
r=requests.get(BASE, params={"$limit":1}, headers=UA, timeout=45)
print(f"[keys] status={r.status_code}", file=sys.stderr)
rows=r.json()
if rows: print("  keys=", sorted(rows[0].keys()), file=sys.stderr)

# 2) 以全文搜尋 E-MINI,找 S&P 500 最新列
r=requests.get(BASE, params={"$q":"E-MINI","$order":"report_date_as_yyyy_mm_dd DESC","$limit":60}, headers=UA, timeout=60)
data=r.json() if r.status_code==200 else []
print(f"[emini] status={r.status_code} rows={len(data)}", file=sys.stderr)
seen=set()
for d in data:
    nm=d.get("market_and_exchange_names","")
    if "S&P 500" in nm and nm not in seen:
        seen.add(nm)
        print(f"  market={nm!r} code={d.get('cftc_contract_market_code')} date={d.get('report_date_as_yyyy_mm_dd')}", file=sys.stderr)
        for k in sorted(d.keys()):
            if any(s in k for s in ("lev_money","asset_mgr","open_interest")) and "spread" not in k:
                print(f"    {k}={d[k]}", file=sys.stderr)
        if len(seen)>=3: break
