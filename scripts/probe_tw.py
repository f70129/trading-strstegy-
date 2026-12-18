#!/usr/bin/env python3
"""下載 6099 景氣指標及燈號 ZIP,列出內容與 CSV 結構。"""
import io, sys, zipfile, requests
UA={"User-Agent":"Mozilla/5.0","Accept":"*/*"}
m=requests.get("https://data.gov.tw/api/v2/rest/dataset/6099",headers=UA,timeout=40).json()
url=None
for d in m.get("result",{}).get("distribution",[]):
    if (d.get("resourceFormat") or "").upper()=="ZIP": url=d.get("resourceDownloadUrl"); break
print(f"zip url found={bool(url)}",file=sys.stderr)
r=requests.get(url,headers=UA,timeout=60)
print(f"download status={r.status_code} bytes={len(r.content)} ct={r.headers.get('Content-Type')}",file=sys.stderr)
try:
    z=zipfile.ZipFile(io.BytesIO(r.content))
    for n in z.namelist():
        print(f"  file={n} size={z.getinfo(n).file_size}",file=sys.stderr)
    # dump 第一個 csv/txt 的表頭與尾列
    for n in z.namelist():
        if n.lower().endswith((".csv",".txt")):
            raw=z.read(n)
            txt=None
            for enc in ("utf-8-sig","big5","cp950","utf-8"):
                try: txt=raw.decode(enc); break
                except: pass
            if txt is None: txt=raw.decode("utf-8","replace")
            lines=[l for l in txt.splitlines() if l.strip()]
            print(f"  --- {n}: {len(lines)} lines ---",file=sys.stderr)
            print(f"    header={lines[0][:260]!r}",file=sys.stderr)
            for l in lines[1:3]: print(f"    row={l[:260]!r}",file=sys.stderr)
            print(f"    last={lines[-1][:260]!r}",file=sys.stderr)
except Exception as e:
    print(f"zip err {e}; head={r.content[:120]!r}",file=sys.stderr)
