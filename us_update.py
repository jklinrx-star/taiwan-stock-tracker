#!/usr/bin/env python3
"""美股每日更新：Yahoo Finance chart API（免金鑰）抓指數與重點個股日線。
寫入 data/data.json 的 us 欄位，保留其他欄位。盤後/盤前價取 meta 欄位並標示，
非即時串流；每日台北清晨由排程執行一次。
用法：python3 us_update.py [data.json 路徑]
"""
import json, sys, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

INDICES = [("^DJI", "道瓊"), ("^GSPC", "標普500"), ("^IXIC", "那斯達克"), ("^SOX", "費城半導體")]
# symbol, 名稱, 產業, 類型, 梯級, 基本面摘要, 買點, 風險
STOCKS = [
 ("NVDA","輝達","AI晶片","短線強勢型","第一梯隊","AI加速器龍頭，12/16低點118.25後兩日反彈14.6%，本益比約15倍（近四季），估值回到歷史低檔區。","守穩140分批；跌回123以下停看","中國出口管制、AI資本支出放緩、反彈後波動大"),
 ("TSM","台積電ADR","晶圓代工","中長線基本面型","第一梯隊","先進製程龍頭，ADR與台股連動，12/21收358.04（+0.84%）。","回測340–350分批","匯率、出口管制、地緣風險"),
 ("AVGO","博通","ASIC/網通","短線強勢型","第一梯隊","AI ASIC與網通晶片，12/21收399.79（+2.24%），近月相對強。","回檔380以下分批，不追高","本益比約41倍偏高、客戶集中"),
 ("MSFT","微軟","雲端/AI","中長線基本面型","第一梯隊","雲端與AI軟體龍頭，現金流穩定，12/21收458.76（+1.46%）。","440–460分批","AI資本支出回收期、估值不低"),
 ("AAPL","蘋果","消費電子","中長線基本面型","第二梯隊","iPhone與服務收入穩定，12/21收342.01（+1.26%），成長動能較溫和。","320以下較舒服","本益比偏高、中國市場競爭"),
 ("GOOGL","Alphabet","廣告/雲端","中長線基本面型","第二梯隊","搜尋廣告與雲端，12/21收290.16（+2.72%），AI產品加速。","270以下分批","反壟斷訴訟、AI搜尋轉型"),
 ("AMZN","亞馬遜","電商/雲端","中長線基本面型","第二梯隊","AWS與電商雙引擎，12/21收269.62（+1.98%）。","250以下分批","消費放緩、資本支出高"),
 ("META","Meta","社群/AI","短線強勢型","第二梯隊","廣告復甦加AI投入，12/21收722.49（+1.41%），近月強勢。","回檔650–680評估，不追高","AI支出大、監管風險"),
 ("MU","美光","記憶體","短線強勢型","第二梯隊","DRAM/HBM受惠AI，財報後賣壓，12/21收800（-0.79%），波動極大。","守穩780小量；跌破700停看","記憶體報價反轉、財測不如預期"),
 ("TSLA","特斯拉","電動車/機器人","短線強勢型","第三梯隊","電動車加機器人題材，12/21收391.54（-0.46%），估值高。","只觀察，回檔340以下再評估","本益比極高、交付與競爭壓力"),
]

def fetch(sym):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=3mo&interval=1d&includePrePost=true" % urllib.parse.quote(sym)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    res = d["chart"]["result"][0]
    ts, q = res["timestamp"], res["indicators"]["quote"][0]
    pts = []
    for i, t in enumerate(ts):
        c = q["close"][i]
        if c:
            pts.append([datetime.fromtimestamp(t, timezone(timedelta(hours=-5))).strftime("%Y-%m-%d"), round(c, 2)])
    meta = res["meta"]
    # 最後一根日K的 close 常為 None，正式收盤在 meta.regularMarketPrice，補上
    if meta.get("regularMarketPrice") and meta.get("regularMarketTime"):
        d = datetime.fromtimestamp(meta["regularMarketTime"], timezone(timedelta(hours=-5))).strftime("%Y-%m-%d")
        if not pts or pts[-1][0] < d:
            pts.append([d, round(meta["regularMarketPrice"], 2)])
        elif pts[-1][0] == d:
            pts[-1][1] = round(meta["regularMarketPrice"], 2)
    return pts, meta

def pct(a, b):
    return round((a / b - 1) * 100, 2) if a and b else None

def build(sym, name, extra=None):
    pts, meta = fetch(sym)
    close = pts[-1][1]; prev = pts[-2][1] if len(pts) > 1 else close
    # 當週：以上週五（或本週第一個交易日前一筆）為基準
    last_date = datetime.strptime(pts[-1][0], "%Y-%m-%d").date()
    monday = last_date - timedelta(days=last_date.weekday())
    week_base = None
    for d, c in pts:
        if datetime.strptime(d, "%Y-%m-%d").date() < monday:
            week_base = c
    row = {
        "symbol": sym, "name": name, "close": close, "date": pts[-1][0],
        "pct": pct(close, prev),
        "pct_week": pct(close, week_base) if week_base else None,
        "pct_20d": pct(close, pts[-21][1]) if len(pts) > 20 else None,
        "series": pts[-60:],
    }
    # 盤前/盤後價（Yahoo meta，可能延遲，標示來源時間）
    for k, label in [("preMarketPrice", "盤前"), ("postMarketPrice", "盤後")]:
        if meta.get(k):
            row["ext_price"] = round(meta[k], 2)
            row["ext_label"] = label
            row["ext_pct"] = pct(meta[k], close)
    if extra:
        row.update(extra)
    return row

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "data/data.json"
    data = json.load(open(path))
    indices, stocks, errors = [], [], []
    for sym, name in INDICES:
        try: indices.append(build(sym, name))
        except Exception as e: errors.append(f"{sym}:{e}")
    for sym, name, sector, typ, tier, reason, entry, risk in STOCKS:
        try:
            stocks.append(build(sym, name, {"sector": sector, "type": typ, "tier": tier,
                                            "reason": reason, "entry": entry, "risk": risk}))
        except Exception as e: errors.append(f"{sym}:{e}")
    if not stocks:
        print("全部抓取失敗，保留舊資料", errors); sys.exit(1)
    now_tpe = datetime.now(timezone(timedelta(hours=8)))
    data["us"] = {
        "as_of": stocks[0]["date"],
        "updated_tpe": now_tpe.strftime("%Y-%m-%d %H:%M"),
        "note": "每日盤後更新（台北清晨）；盤前/盤後價為 Yahoo 延遲報價，非即時串流。美股交易時間台北 22:30–05:00（夏令 21:30–04:00）。研究資訊，不是投資建議。",
        "indices": indices, "stocks": stocks, "errors": errors,
    }
    json.dump(data, open(path, "w"), ensure_ascii=False)
    print("us updated", data["us"]["as_of"], len(indices), "indices", len(stocks), "stocks", errors)

if __name__ == "__main__":
    main()
