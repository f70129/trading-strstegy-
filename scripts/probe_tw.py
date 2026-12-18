#!/usr/bin/env python3
"""深掘:6099 景氣指標及燈號 下載資源 + 搜尋台灣 PMI 資料集。"""
import json, sys, requests
UA={"User-Agent":"Mozilla/5.0","Accept":"*/*"}
def gj(u,**kw):
    try:
        r=requests.get(u,headers=UA,timeout=40,**kw); 
        try: return r.status_code, r.json()
        except: return r.status_code, r.text[:200]
    except Exception as e: return None, str(e)

# 1) 6099 完整 metadata → 下載資源 URL / 格式
st,j=gj("https://data.gov.tw/api/v2/rest/dataset/6099")
print(f"[6099] status={st}",file=sys.stderr)
if isinstance(j,dict):
    res=j.get("result",{})
    print(f"  title={res.get('title')}",file=sys.stderr)
    for d in res.get("distribution",[]):
        print(f"  dist fmt={d.get('resourceFormat')} url={d.get('resourceDownloadUrl')}",file=sys.stderr)

# 2) 搜尋 PMI / 採購經理人 資料集
for u in [
    "https://data.gov.tw/api/v2/rest/dataset?q=%E6%8E%A1%E8%B3%BC%E7%B6%93%E7%90%86%E4%BA%BA&limit=8",
    "https://data.gov.tw/api/v2/rest/dataset?q=PMI&limit=8",
    "https://data.gov.tw/api/front/dataset/search?keyword=%E6%8E%A1%E8%B3%BC%E7%B6%93%E7%90%86%E4%BA%BA&limit=8",
]:
    st,j=gj(u)
    print(f"[search] {u[:70]} -> {st}",file=sys.stderr)
    if isinstance(j,dict):
        items=(j.get("result",{}) or {})
        arr=items.get("results") or items.get("dataset") or items.get("datasets") or (j.get("result") if isinstance(j.get("result"),list) else [])
        if isinstance(arr,list):
            for it in arr[:8]:
                print(f"    id={it.get('datasetId') or it.get('id')} title={it.get('title')}",file=sys.stderr)
        else:
            print(f"    keys={list(items.keys())[:10]}",file=sys.stderr)
