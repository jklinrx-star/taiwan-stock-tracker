#!/usr/bin/env python3
"""更新梯級個股的當週/近5日/近20日漲跌（證交所 STOCK_DAY）。"""
import json, time, urllib.request
from datetime import datetime, timedelta, timezone

TPE = timezone(timedelta(hours=8))
HDR = {"User-Agent": "Mozilla/5.0"}

def month(code, ym):
    url = f"https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY?response=json&date={ym}01&stockNo={code}"
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    out = []
    for row in d.get("data", []):
        y, m, dd = row[0].split("/")
        out.append((f"{int(y)+1911}-{m}-{dd}", float(row[6].replace(",", ""))))
    return out

def update_tiers(tiers, today=None):
    today = today or datetime.now(TPE).date()
    monday = today - timedelta(days=today.weekday())
    prev_friday = monday - timedelta(days=3)
    months = sorted({(today - timedelta(days=45)).strftime("%Y%m"), today.strftime("%Y%m")})
    for t in tiers:
        try:
            hist = []
            for ym in months:
                hist += month(t["code"], ym)
            hist = sorted(dict(hist).items())
            closes = [c for _, c in hist]
            last = closes[-1]
            base = [c for dt, c in hist if dt <= prev_friday.isoformat()]
            t["close_latest"] = last
            t["close_prev"] = closes[-2] if len(closes) >= 2 else last
            t["pct"] = round((last / t["close_prev"] - 1) * 100, 2)
            t["price_date"] = hist[-1][0]
            t["pct_week"] = round((last / base[-1] - 1) * 100, 2) if base else None
            t["pct_5d"] = round((last / closes[-6] - 1) * 100, 2) if len(closes) >= 6 else None
            t["pct_20d"] = round((last / closes[-21] - 1) * 100, 2) if len(closes) >= 21 else None
        except Exception as e:
            print("stock failed", t["code"], e)
        time.sleep(0.4)
    return tiers
