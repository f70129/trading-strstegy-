#!/usr/bin/env python3
"""TEMP probe #2: 找中經院 PMI 細項指標(新增訂單/出口訂單/未完成訂單/客戶存貨/半年展望)的結構化來源。
探 CIER 官網的歷史資料檔連結,以及 index.ndc.gov.tw PMI 查詢系統的資料 API。用完即刪。
"""
import re
import sys

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,*/*"}

CIER_PAGES = [
    "https://www.cier.edu.tw/en/eco_cat/pmi-en/",
    "https://www.cier.edu.tw/eco_cat/pmi",
    "https://www.cier.edu.tw/eco_cat/%E7%B6%93%E6%BF%9F%E8%A9%95%E6%9E%90/pmi",
]
NDC_PMI = "https://index.ndc.gov.tw/n/zh_tw/PMI"


def get(url, t=45):
    r = requests.get(url, headers=UA, timeout=t)
    print(f"  GET {url[:90]} -> {r.status_code} ct={r.headers.get('content-type','')} bytes={len(r.content)}")
    r.raise_for_status()
    return r


def scan_links(html, base):
    hrefs = re.findall(r'href=["\']([^"\']+)["\']', html, re.I)
    srcs = re.findall(r'src=["\']([^"\']+)["\']', html, re.I)
    keys = ("xls", "xlsx", "csv", "download", "historical", "歷史", "data", "pmi", "detail/")
    hits = []
    for u in set(hrefs + srcs):
        lu = u.lower()
        if any(k in lu for k in ("xls", "csv", "download")) or "歷史" in u or "historical" in lu:
            hits.append(u)
    return hits


def main():
    print("===== CIER pages =====")
    for p in CIER_PAGES:
        try:
            r = get(p)
            html = r.text
            hits = scan_links(html, p)
            print(f"  candidate data links ({len(hits)}):")
            for h in hits[:30]:
                print("     ", h[:160])
            # 直接找 .xls/.xlsx/.csv 完整連結
            files = re.findall(r'https?://[^"\'\s]+\.(?:xls|xlsx|csv)', html, re.I)
            for f in set(files)[:20] if False else list(set(files))[:20]:
                print("    FILE:", f[:170])
        except Exception as e:
            print("  ERR:", e)
    print("\n===== NDC PMI query system =====")
    try:
        r = get(NDC_PMI)
        html = r.text
        # 找資料 API 端點
        apis = re.findall(r'["\'](/[^"\']*(?:json|api|data|getdata|chart)[^"\']*)["\']', html, re.I)
        full = re.findall(r'https?://[^"\'\s]+(?:json|api|getData|chart)[^"\'\s]*', html, re.I)
        print("  relative api-ish:")
        for a in list(set(apis))[:30]:
            print("     ", a[:160])
        print("  absolute api-ish:")
        for a in list(set(full))[:20]:
            print("     ", a[:160])
        # script 檔(資料可能在 js 內)
        js = re.findall(r'src=["\']([^"\']+\.js[^"\']*)["\']', html, re.I)
        print("  scripts:", [j[:80] for j in js[:15]])
    except Exception as e:
        print("  ERR:", e)


if __name__ == "__main__":
    main()
