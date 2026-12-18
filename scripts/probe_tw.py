#!/usr/bin/env python3
"""探測台灣 PMI 分項 / 國發會景氣 的免費程式化來源。"""
import json, re, sys, requests
UA={"User-Agent":"Mozilla/5.0","Accept":"*/*"}
def g(u,**kw):
    try:
        r=requests.get(u,headers=UA,timeout=40,**kw); return r.status_code, r
    except Exception as e: return None, e

# 1) FinMind datalist:找 PMI/景氣/指標 相關資料集
st,r=g("https://api.finmindtrade.com/api/v4/datalist")
if st==200:
    try:
        ds=r.json().get("data",[])
        print(f"[finmind] datasets={len(ds)}",file=sys.stderr)
        for name in ds:
            s=str(name)
            if any(k in s for k in ("PMI","Business","Indicator","Manufactur","Pmi","Cycle","Monitor","Macro","Sentiment")):
                print(f"  fm_ds={s}",file=sys.stderr)
    except Exception as e: print(f"[finmind] parse err {e}",file=sys.stderr)
else:
    print(f"[finmind] datalist status={st} {r}",file=sys.stderr)

# 2) 國發會景氣指標 開放資料(data.gov.tw / NDC)
for u in [
    "https://data.gov.tw/api/v2/rest/dataset/6099",          # 景氣對策信號(猜)
    "https://index.ndc.gov.tw/n/json/data/eco",              # NDC 系統(猜)
    "https://www.cier.edu.tw/site/cier/public/data/PMI.json" # CIER(猜)
]:
    st,r=g(u)
    head=(r.text[:160] if hasattr(r,'text') else str(r))
    print(f"[tw] {u} -> {st} head={head!r}",file=sys.stderr)
