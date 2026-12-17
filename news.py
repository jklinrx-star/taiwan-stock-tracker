#!/usr/bin/env python3
"""每日可靠新聞整理：抓經濟日報 RSS 與 Google News（限定中央社、工商時報來源），
依關鍵字分類、去重，寫入 data/news.json。只保留標題、來源、連結、時間，不轉載內文。"""
import json, re, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote

TPE = timezone(timedelta(hours=8))
FEEDS = [
    ("經濟日報", "https://money.udn.com/rssfeed/news/1001/5590"),
    ("中央社", "https://news.google.com/rss/search?q=" + quote("台股 OR 台積電 OR 加權指數 site:cna.com.tw") + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"),
    ("工商時報", "https://news.google.com/rss/search?q=" + quote("台股 OR 台積電 OR 加權指數 site:ctee.com.tw") + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"),
    ("Reuters", "https://news.google.com/rss/search?q=" + quote("Taiwan stocks OR TSMC OR Taiwan semiconductor site:reuters.com") + "&hl=en-US&gl=US&ceid=US:en"),
    ("Bloomberg", "https://news.google.com/rss/search?q=" + quote("Taiwan stocks OR TSMC site:bloomberg.com") + "&hl=en-US&gl=US&ceid=US:en"),
    ("Focus Taiwan", "https://news.google.com/rss/search?q=" + quote("Taiwan stocks OR TSMC site:focustaiwan.tw") + "&hl=en-US&gl=US&ceid=US:en"),
    ("Nikkei Asia", "https://news.google.com/rss/search?q=" + quote("Taiwan TSMC semiconductor site:asia.nikkei.com") + "&hl=en-US&gl=US&ceid=US:en"),
]

from datetime import date as _date, timedelta as _td
for _src,_site in [("中央社","cna.com.tw"),("工商時報","ctee.com.tw")]:
    for _w in range(4):
        _end=_date.today()-_td(days=7*_w); _start=_end-_td(days=7)
        for _topic in ["台股 半導體 AI","台股 法人 外資 金融 航運"]:
            FEEDS.append((_src,"https://news.google.com/rss/search?q="+quote(f"{_topic} after:{_start} before:{_end} site:{_site}")+"&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"))

KEYWORDS = ["台股", "加權", "台積電", "外資", "投信", "法人", "半導體", "AI", "輝達", "Fed", "聯準會",
            "央行", "升息", "降息", "鴻海", "世芯", "中華電", "櫃買", "融資", "國安基金", "台指期",
            "Taiwan", "TSMC", "semiconductor", "Taipei", "Foxconn", "chip"]
CATEGORIES = [
    ("國際/總經", ["Fed", "聯準會", "升息", "降息", "CPI", "通膨", "美股", "費半", "日銀", "日本央行"]),
    ("半導體/AI", ["台積電", "半導體", "AI", "輝達", "世芯", "鴻海", "晶片", "CoWoS", "伺服器"]),
    ("法人/籌碼", ["外資", "投信", "法人", "融資", "台指期", "國安基金", "限空"]),
    ("金融/政策", ["央行", "金控", "銀行", "保險", "金管會"]),
    ("航運/航空", ["航運", "長榮", "陽明", "萬海", "華航", "長榮航", "貨櫃", "運價"]),
    ("電信/傳產", ["中華電", "台灣大", "遠傳", "電信", "鋼鐵", "水泥", "塑化"]),
    ("生技/綠能", ["生技", "藥華", "新藥", "綠能", "太陽能", "風電", "儲能"]),
    ("工業電腦/電子", ["研華", "工業電腦", "智邦", "台達電", "廣達", "緯創", "伺服器", "網通"]),
]

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()

def clean(text):
    return re.sub(r"<[^>]+>", "", text or "").strip()

def categorize(title):
    for name, kws in CATEGORIES:
        if any(k in title for k in kws):
            return name
    return "大盤/產業"

def collect():
    items, seen = [], set()
    for source, url in FEEDS:
        try:
            root = ET.fromstring(fetch(url))
        except Exception as e:
            print("feed failed", source, e)
            continue
        for item in root.iter("item"):
            title = clean(item.findtext("title"))
            link = clean(item.findtext("link"))
            # Google News 標題尾端帶來源名，去掉
            title = re.sub(r"\s*-\s*(中央社|工商時報|經濟日報).*$", "", title)
            if not title or title in seen:
                continue
            if not any(k in title for k in KEYWORDS):
                continue
            seen.add(title)
            try:
                dt = parsedate_to_datetime(item.findtext("pubDate")).astimezone(TPE)
                when = dt.strftime("%m/%d %H:%M")
                ts = dt.timestamp()
            except Exception:
                when, ts = "", 0
            items.append({"title": title, "source": source, "link": link,
                          "time": when, "ts": ts, "category": categorize(title)})
    items.sort(key=lambda x: -x["ts"])
    for it in items:
        it.pop("ts", None)
    return items[:600]

def highlights(items):
    """重點摘要：各分類取最新一則，組成當下重點。"""
    seen, out = set(), []
    for it in items:
        if it["category"] in seen:
            continue
        seen.add(it["category"])
        out.append({"category": it["category"], "title": it["title"],
                    "source": it["source"], "link": it["link"], "time": it["time"]})
        if len(out) >= 5:
            break
    return out

def main():
    news = collect()
    out = {"updated": datetime.now(TPE).strftime("%Y-%m-%d %H:%M"), "items": news}
    Path("data/news.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("news", len(news))

if __name__ == "__main__":
    main()
