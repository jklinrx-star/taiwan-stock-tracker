#!/usr/bin/env python3
"""盤後更新：抓當日加權指數開高低收、成交值、三大法人，append 到 data/data.json。
當日事件與隱藏訊號由每日盤後監測補寫；本程式先以量價/法人規則產生推測訊號。
資料來源：證交所 FMTQIK、BFI82U、MI_5MINS_HIST。"""
import json, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

TPE = timezone(timedelta(hours=8))
HDR = {"User-Agent": "Mozilla/5.0"}

def fetch(url):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def num(s):
    return float(str(s).replace(",", ""))

def refresh(data, now, path):
    refresh(data, now, path)
    data["updated"] = today
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    print("已新增", today, close)

if __name__ == "__main__":
    main()
