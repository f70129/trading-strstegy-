#!/usr/bin/env python3
"""TEMP probe: 探測 data.gov.tw #6100 臺灣採購經理人指數 的檔案結構。
列出 distribution 下載連結、ZIP 內檔名、各 CSV 表頭 + 最後兩列。用完即刪。
"""
import csv
import io
import sys
import zipfile

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; probe/1.0)", "Accept": "*/*"}


def get(url, t=60):
    r = requests.get(url, headers=UA, timeout=t)
    r.raise_for_status()
    return r


def iter_urls(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from iter_urls(v)
    elif isinstance(o, list):
        for v in o:
            yield from iter_urls(v)
    elif isinstance(o, str) and o.startswith("http"):
        yield o


def dump_csv(label, raw):
    text = None
    for enc in ("utf-8-sig", "utf-8", "big5", "cp950"):
        try:
            text = raw.decode(enc)
            print(f"    [{label}] decoded as {enc}")
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = raw.decode("utf-8", "replace")
    rows = list(csv.reader(io.StringIO(text)))
    print(f"    [{label}] {len(rows)} lines")
    if rows:
        print(f"    header= {rows[0]}")
    for r in rows[1:3]:
        print(f"    row=    {r}")
    if len(rows) > 3:
        print(f"    last=   {rows[-1]}")


def main():
    meta = get("https://data.gov.tw/api/v2/rest/dataset/6100").json()
    res = meta.get("result", meta)
    dists = res.get("distribution") or res.get("distributions") or []
    print(f"distributions: {len(dists)}")
    for d in dists:
        print("  dist:", {k: d.get(k) for k in ("resourceName", "resourceFormat", "resourceDownloadUrl")})
    urls = [u for u in iter_urls(meta) if "Download.ashx" in u or u.lower().endswith((".zip", ".csv", ".xls", ".xlsx"))]
    print("download-ish urls:")
    for u in urls[:8]:
        print("   ", u[:160])
    if not urls:
        print("NO download url found; dumping top-level keys:", list(res.keys()))
        return
    for u in urls[:3]:
        print(f"\n==== fetching {u[:120]} ====")
        try:
            content = get(u).content
            print("bytes:", len(content), "head:", content[:8])
            if content[:2] == b"PK":
                zf = zipfile.ZipFile(io.BytesIO(content))
                print("ZIP members:")
                for n in zf.namelist():
                    print("   ", n, zf.getinfo(n).file_size)
                for n in zf.namelist():
                    if n.lower().endswith(".csv") and not n.split("/")[-1].startswith("schema"):
                        print(f"\n  --- {n} ---")
                        dump_csv(n, zf.read(n))
            else:
                dump_csv(u.split("/")[-1][:30], content)
        except Exception as e:
            print("fetch err:", e)


if __name__ == "__main__":
    main()
