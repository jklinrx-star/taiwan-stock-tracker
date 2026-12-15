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

def main():
    now = datetime.now(TPE)
    if now.weekday() >= 5:
        print("週末，略過")
        return
    path = Path("data/data.json")
    data = json.loads(path.read_text())
    today = now.strftime("%Y-%m-%d")
    if any(d["date"] == today for d in data["days"]):
        print("今日已存在，略過")
        return
    ym = now.strftime("%Y%m01")
    mkt = fetch(f"https://www.twse.com.tw/exchangeReport/FMTQIK?response=json&date={ym}")
    row = next((r for r in mkt["data"] if r[0].endswith(now.strftime("/%d"))), None)
    if not row:
        print("今日非交易日或資料未公布")
        return
    ohlc = fetch(f"https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST?response=json&date={ym}")
    orow = next(r for r in ohlc["data"] if r[0].endswith(now.strftime("/%d")))
    inst = fetch(f"https://www.twse.com.tw/fund/BFI82U?response=json&dayDate={now:%Y%m%d}&type=day")
    vals = {r[0]: num(r[3]) / 1e8 for r in inst["data"]}
    close, chg = num(row[4]), num(row[5])
    prev = close - chg
    pct = chg / prev * 100
    o, h, l = num(orow[1]), num(orow[2]), num(orow[3])
    days = data["days"]
    vol_ratio = (num(row[2]) / 1e8) / (sum(d["turnover"] for d in days[-20:]) / min(20, len(days)))
    foreign = vals.get("外資及陸資(不含外資自營商)", 0)
    trust = vals.get("投信", 0)
    notes = []
    if foreign < -300 and pct > -1:
        notes.append("外資大賣但指數抗跌，疑有承接/護盤")
    if foreign < -100 and trust > 50:
        notes.append("外資賣、投信買，內資撐盤")
    if foreign < -100 and trust < -50:
        notes.append("外資投信同步賣，法人撤退確認")
    if pct < -2 and vol_ratio > 1.2:
        notes.append("爆量大跌，疑停損/斷頭賣壓")
    if pct < -1 and vol_ratio < 0.75:
        notes.append("量縮下跌，賣壓可能衰竭或觀望")
    streak = 0
    for d in reversed(days):
        if (d["foreign"] > 0) == (foreign > 0):
            streak += 1
        else:
            break
    streak = (streak + 1) * (1 if foreign > 0 else -1)
    days.append({
        "date": today, "weekday": "一二三四五六日"[now.weekday()], "close": close, "chg": chg,
        "pct": round(pct, 2), "cum_pct": round((close / 49822.55 - 1) * 100, 2),
        "turnover": round(num(row[2]) / 1e8, 2), "foreign": round(foreign, 2),
        "trust": round(trust, 2),
        "dealer": round(vals.get("自營商(自行買賣)", 0) + vals.get("自營商(避險)", 0), 2),
        "total": round(vals.get("合計", 0), 2), "event": "（待盤後監測補寫當日事件）",
        "open": o, "high": h, "low": l, "amp": round((h - l) / prev * 100, 2),
        "close_pos": round((close - l) / (h - l), 3) if h > l else 0.5,
        "vol_ratio": round(vol_ratio, 3), "foreign_streak": streak,
        "hidden": ("；".join(notes[:2]) if notes else "無明顯隱藏訊號，依當日事件解讀") + "（推測）"})
    try:
        from stocks import update_tiers
        update_tiers(data.get("tiers", []))
    except Exception as e:
        print("stocks failed", e)
    try:
        from extras import collect as collect_extras
        data["extras"] = collect_extras(now.strftime("%Y%m%d"))
    except Exception as e:
        print("extras failed", e)
    try:
        from news import collect, highlights
        _items = collect()
        data["news"] = {"updated": now.strftime("%Y-%m-%d %H:%M"), "items": _items, "highlights": highlights(_items)}
    except Exception as e:
        print("news failed", e)
    data["updated"] = today
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    print("已新增", today, close)

if __name__ == "__main__":
    main()
