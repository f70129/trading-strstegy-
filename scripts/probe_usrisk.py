#!/usr/bin/env python3
"""查 NAAIM 各嵌入端點的最新日期,找是否有比 table 更新的資料。"""
import html as H, re, sys, requests
UA={"User-Agent":"Mozilla/5.0","Accept":"*/*"}
def g(u):
    r=requests.get(u,headers=UA,timeout=40); return r.status_code, r.content.decode("utf-8","replace")

# number
st,t=g("https://index.naaim.org/embeddable/number")
m=re.search(r'class="h1[^"]*"[^>]*>([\d.]+)',t); print(f"[number] {st} value={m.group(1) if m else '?'}",file=sys.stderr)

# table newest
st,t=g("https://index.naaim.org/embeddable/table")
dates=re.findall(r'(\d{1,2}/\d{1,2}/\d{4})',t)
print(f"[table] {st} rows~{len(dates)} newest={dates[0] if dates else '?'} oldest={dates[-1] if dates else '?'}",file=sys.stderr)

# chart: canvas data 屬性內含 JSON(HTML escaped)
st,t=g("https://index.naaim.org/embeddable/chart")
mm=re.search(r'data-[a-z-]*chartjs[^=]*="([^"]+)"',t) or re.search(r'<canvas[^>]+data-controller="[^"]*"[^>]+(?:config|chartjs[^=]*)="([^"]+)"',t)
raw=None
cm=re.search(r'(\{&quot;type&quot;.*?\})"></canvas>',t,re.S) or re.search(r'="(\{&quot;type&quot;.*?)"\s*>',t,re.S)
if cm:
    j=H.unescape(cm.group(1))
    labs=re.findall(r'"([0-9]{1,2}/[0-9]{1,2}/[0-9]{4}|[0-9]{4}-[0-9]{2}-[0-9]{2})"',j)
    print(f"[chart] {st} labelcount={len(labs)} first={labs[:2]} last={labs[-2:] if labs else '?'}",file=sys.stderr)
    print(f"[chart] head={j[:200]!r}",file=sys.stderr)
else:
    print(f"[chart] {st} no canvas json; snippet={t[-300:]!r}",file=sys.stderr)

# 主站頁面是否寫出最新 as-of 日期/數值
st,t=g("https://naaim.org/programs/naaim-exposure-index/")
for kw in ["as of","most recent","week ending","Exposure Index was","reported"]:
    i=t.lower().find(kw.lower())
    if i>=0: print(f"[page] {kw}: {re.sub(r'<[^>]+>','',t[i:i+120])!r}",file=sys.stderr)
