#!/usr/bin/env python3
"""盤中追蹤：交易日 09:00-13:30 每 15 分鐘抓加權指數與第一梯隊個股報價，
寫入 data/intraday.json，異常（關鍵價位/大漲跌）記入 alerts。
資料來源：證交所 MIS 公開報價（可能延遲數分鐘）。"""
import json, os, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

TPE = timezone(timedelta(hours=8))
WATCH = [("t00", "加權指數", "tse_t00.tw"), ("2330", "台積電", "tse_2330.tw"),
         ("2317", "鴻海", "tse_2317.tw"), ("3037", "欣興", "tse_3037.tw"),
         ("2395", "研華", "tse_2395.tw")]
def tier_codes():
    try:
        d = json.loads(Path("data/data.json").read_text())
        return [(t["code"], t["name"], f"tse_{t['code']}.tw") for t in d.get("tiers", [])]
    except Exception:
        return []
LEVELS = {"t00": 37000, "2330": 2000}
THRESH = {}

def fetch():
    chans = "|".join(c for _, _, c in WATCH + [x for x in tier_codes() if x[0] not in {w[0] for w in WATCH}])
    url = f"https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch={chans}&json=1&delay=0"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r).get("msgArray", [])
        except Exception as e:
            print("fetch retry", attempt, e)
    return []

def fetch_fugle(codes):
    """Fugle 即時行情（需 FUGLE_API_KEY 環境變數）。"""
    key = os.environ.get("FUGLE_API_KEY", "")
    if not key:
        return []
    out = []
    for code in codes:
        sym = "IX0001" if code == "t00" else code
        u = f"https://api.fugle.tw/marketdata/v1.0/stock/intraday/quote/{sym}"
        try:
            req = urllib.request.Request(u, headers={"X-API-KEY": key})
            d = json.load(urllib.request.urlopen(req, timeout=15))
            out.append({"c": code, "z": str(d.get("lastPrice") or d.get("closePrice") or "-"),
                        "y": str(d.get("previousClose") or 0), "t": (d.get("lastUpdated") or "")[11:19],
                        "b": "", "a": "", "pz": "-"})
        except Exception as e:
            print("fugle failed", code, e)
    return out

def _positive(values):
    out = []
    for x in values:
        try:
            v = float(x)
        except (TypeError, ValueError):
            continue
        if v > 0:
            out.append(v)
    return out

def price(q):
    # 漲停/跌停時 MIS 可能回傳 0.0000 或 "-"，0 不是現價，必須忽略，
    # 否則會誤報 -100% 或把價格算成一半。
    z = _positive([q.get("z", "-")])
    if z:
        return z[0]
    bids = _positive((q.get("b") or "").split("_"))
    asks = _positive((q.get("a") or "").split("_"))
    if bids and asks:
        return (bids[0] + asks[0]) / 2
    if bids:
        return bids[0]
    if asks:
        return asks[0]
    return None

def backfill(series):
    """用 Yahoo 5 分鐘資料補齊自開盤走勢，排程漏跑也能自癒。"""
    import urllib.parse
    for code in list(series):
        sym = "^TWII" if code == "t00" else code + ".TW"
        u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=1d&interval=5m"
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            r = json.load(urllib.request.urlopen(req, timeout=15))["chart"]["result"][0]
            today = datetime.now(TPE).date()
            pts = [[datetime.fromtimestamp(t, TPE).strftime("%H:%M"), round(c, 2)]
                   for t, c in zip(r.get("timestamp", []), r["indicators"]["quote"][0]["close"])
                   if c and datetime.fromtimestamp(t, TPE).date() == today]
            merged = {p[0]: p[1] for p in pts}
            for tm, v in series.get(code, []):
                merged[tm] = v
            series[code] = [[k, merged[k]] for k in sorted(merged)]
        except Exception:
            pass
    return series

def main():
    now = datetime.now(TPE)
    if now.weekday() >= 5 or not ("08:30" <= now.strftime("%H:%M") <= "13:35"):
        print("非交易時段，略過")
        return
    quotes, alerts = [], []
    raw = fetch_fugle([c for c, _, _ in WATCH]) or fetch()
    series = {}
    try:
        old = json.loads(Path("data/intraday.json").read_text())
        if str(old.get("updated", "")).startswith(now.strftime("%Y-%m-%d")):
            series = old.get("series", {})
    except Exception:
        pass
    for code, name, _ in WATCH + [x for x in tier_codes() if x[0] not in {w[0] for w in WATCH}]:
        q = next((x for x in raw if x.get("c") == code), None)
        if not q:
            continue
        trial = _positive([q.get("pz", "-")])
        p = trial[0] if trial and now.strftime("%H:%M") < "09:00" else price(q)
        try:
            prev = float(q.get("y", 0) or 0)
        except (TypeError, ValueError):
            continue
        if p is None or not prev:
            continue
        pct = (p / prev - 1) * 100
        pts = series.setdefault(code, [])
        if not pts or pts[-1][0] != now.strftime("%H:%M"):
            pts.append([now.strftime("%H:%M"), round(p, 2)])
        if code not in {w[0] for w in WATCH}:
            continue
        quotes.append({"code": code, "name": name, "price": round(p, 2),
                       "pct": round(pct, 2), "time": q.get("t", ""),
                       "trial": bool(trial and now.strftime("%H:%M") < "09:00")})
        if code in LEVELS and p < LEVELS[code]:
            alerts.append(f"{now:%m/%d %H:%M} {name} {p:,.2f}，跌破 {LEVELS[code]:,} 關卡")
        if code != "t00" and abs(pct) >= THRESH.get(code, 3.0):
            alerts.append(f"{now:%m/%d %H:%M} {name} 盤中 {pct:+.2f}%，價格 {p:,.2f}")
    series = backfill(series)
    if not quotes:
        prevs = {}
        try:
            d = json.loads(Path("data/data.json").read_text())
            prevs = {t["code"]: t.get("close_latest") for t in d.get("tiers", [])}
            prevs["t00"] = d["days"][-1]["close"]
        except Exception:
            pass
        for code, name, _ in WATCH:
            pts = series.get(code, [])
            if pts and prevs.get(code):
                p = pts[-1][1]
                quotes.append({"code": code, "name": name, "price": p,
                               "pct": round((p / prevs[code] - 1) * 100, 2),
                               "time": pts[-1][0] + ":00", "trial": False})
    out = {"updated": now.strftime("%Y-%m-%d %H:%M"), "quotes": quotes, "alerts": alerts, "series": series}
    Path("data/intraday.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False))

if __name__ == "__main__":
    main()
