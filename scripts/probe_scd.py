#!/usr/bin/env python3
"""TEMP probe: data.gov.tw #10749 證券劃撥存款 結構。列出下載連結、表頭、最後幾列。用完即刪。"""
import csv, io, zipfile, requests
UA={"User-Agent":"Mozilla/5.0 (compatible; probe/1.0)","Accept":"*/*"}
def get(u,t=60):
    r=requests.get(u,headers=UA,timeout=t); r.raise_for_status(); return r
def iurls(o):
    if isinstance(o,dict):
        for v in o.values(): yield from iurls(v)
    elif isinstance(o,list):
        for v in o: yield from iurls(v)
    elif isinstance(o,str) and o.startswith("http"): yield o
def dump(label,raw):
    text=None
    for enc in ("utf-8-sig","utf-8","big5","cp950"):
        try: text=raw.decode(enc); print(f"  [{label}] decoded {enc}"); break
        except UnicodeDecodeError: continue
    if text is None: text=raw.decode("utf-8","replace")
    rows=list(csv.reader(io.StringIO(text)))
    print(f"  [{label}] {len(rows)} lines")
    for i,r in enumerate(rows[:4]): print(f"   r{i}= {r}")
    for r in rows[-3:]: print(f"   last= {r}")
def main():
    meta=get("https://data.gov.tw/api/v2/rest/dataset/10749").json()
    res=meta.get("result",meta)
    dists=res.get("distribution") or res.get("distributions") or []
    print("distributions:",len(dists))
    for d in dists: print("  dist:",{k:d.get(k) for k in ("resourceName","resourceFormat","resourceDownloadUrl")})
    urls=[u for u in iurls(meta) if "Download.ashx" in u or u.lower().endswith((".csv",".zip",".xls",".xlsx"))]
    print("urls:",[u[:150] for u in urls[:6]])
    for u in urls[:3]:
        print(f"\n==== {u[:120]} ====")
        try:
            c=get(u).content; print("bytes:",len(c),"head:",c[:8])
            if c[:2]==b"PK":
                zf=zipfile.ZipFile(io.BytesIO(c))
                print("members:",zf.namelist())
                for n in zf.namelist():
                    if n.lower().endswith(".csv") and not n.split("/")[-1].startswith("schema"):
                        print(f"-- {n} --"); dump(n,zf.read(n))
            else: dump(u.split("/")[-1][:28],c)
        except Exception as e: print("err:",e)
if __name__=="__main__": main()
