#!/usr/bin/env python3
"""TEMP probe #3: 抓 CIER PMI 歷史資料 xlsx,列出工作表、欄位表頭、最後兩列。用完即刪。"""
import io
import re

import openpyxl
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120 Safari/537.36",
      "Accept": "text/html,*/*"}
PAGE = "https://www.cier.edu.tw/en/eco_cat/pmi-en/"
ZH = "https://www.cier.edu.tw/eco_cat/pmi-tw"  # 猜中文頁


def get(url, t=60):
    r = requests.get(url, headers=UA, timeout=t)
    r.raise_for_status()
    return r


def dump_xlsx(label, content):
    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    print(f"\n#### {label}  sheets={wb.sheetnames}")
    for sn in wb.sheetnames[:4]:
        ws = wb[sn]
        rows = list(ws.iter_rows(values_only=True))
        print(f"  -- sheet '{sn}'  dims={ws.max_row}x{ws.max_column}  ({len(rows)} rows) --")
        for i, r in enumerate(rows[:5]):
            print(f"    r{i}= {r}")
        if len(rows) > 6:
            print(f"    r[-2]= {rows[-2]}")
            print(f"    r[-1]= {rows[-1]}")


def main():
    html = get(PAGE).text
    files = sorted(set(re.findall(r'https?://[^"\'\s]+\.xlsx', html, re.I)))
    print("xlsx links found:")
    for f in files:
        print("   ", f)
    for f in files:
        try:
            print(f"\n==== downloading {f.split('/')[-1]} ====")
            content = get(f).content
            print("bytes:", len(content))
            dump_xlsx(f.split("/")[-1], content)
        except Exception as e:
            print("  ERR:", e)
    # 嘗試中文頁(欄位名稱可能是中文)
    for zh in (ZH, "https://www.cier.edu.tw/eco_cat/台灣製造業pmi"):
        try:
            r = get(zh)
            zfiles = sorted(set(re.findall(r'https?://[^"\'\s]+\.xlsx', r.text, re.I)))
            print(f"\nZH page {zh} -> {r.status_code}, xlsx:", zfiles[:6])
        except Exception as e:
            print(f"\nZH page {zh} ERR:", e)


if __name__ == "__main__":
    main()
