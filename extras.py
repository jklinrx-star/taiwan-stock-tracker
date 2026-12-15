#!/usr/bin/env python3
"""抓類股強弱（證交所 MI_INDEX）與美股/ADR（Yahoo Finance），供儀表板使用。"""
import json, urllib.request
from datetime import datetime, timezone, timedelta

TPE = timezone(timedelta(hours=8))
HDR = {"User-Agent": "Mozilla/5.0"}
SECTORS = ["半導體類指數", "電子類指數", "金融保險類指數", "航運類指數", "塑膠類指數",
           "鋼鐵類指數", "食品類指數", "紡織纖維類指數", "電機機械類指數", "生技醫療類指數",
           "觀光餐旅類指數", "建材營造類指數", "油電燃氣類指數", "通信網路類指數", "資訊服務類指數"]
US = [("^SOX", "費城半導體"), ("TSM", "台積電 ADR"), ("NVDA", "輝達"), ("^GSPC", "S&P 500"), ("^IXIC", "那斯達克")]

def fetch_json(url):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def sectors(date_str):
    d = fetch_json(f"https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?response=json&date={date_str}&type=IND")
    out = []
    for table in d.get("tables", []):
        for row in table.get("data", []):
            if row[0] in SECTORS:
                pct = float(row[4])
                out.append({"name": row[0].replace("類指數", ""), "close": float(row[1].replace(",", "")), "pct": pct})
    out.sort(key=lambda x: -x["pct"])
    return out

def us_market():
    out = []
    for sym, name in US:
        try:
            d = fetch_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=5d&interval=1d")
            meta = d["chart"]["result"][0]["meta"]
            out.append({"symbol": sym, "name": name,
                        "price": round(meta["regularMarketPrice"], 2),
                        "pct": round(meta.get("regularMarketChangePercent", 0), 2)})
        except Exception as e:
            print("us failed", sym, e)
    return out

def collect(date_str=None):
    date_str = date_str or datetime.now(TPE).strftime("%Y%m%d")
    result = {"updated": datetime.now(TPE).strftime("%Y-%m-%d %H:%M")}
    try:
        result["sectors"] = sectors(date_str)
    except Exception as e:
        print("sectors failed", e)
        result["sectors"] = []
    result["us"] = us_market()
    return result

if __name__ == "__main__":
    print(json.dumps(collect("20261215"), ensure_ascii=False, indent=1))
