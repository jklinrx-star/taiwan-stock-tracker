#!/usr/bin/env python3
"""每小時更新新聞：與既有累積合併，保留近 30 天重要新聞。"""
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from news import collect, highlights

TPE = timezone(timedelta(hours=8))
p = Path("data/data.json")
data = json.loads(p.read_text())
old = ((data.get("news") or {}).get("items")) or []
merged = {}
for it in old + collect():
    merged[it["title"]] = it
cutoff = (datetime.now(TPE) - timedelta(days=30)).strftime("%m/%d")
items = sorted(merged.values(), key=lambda x: x.get("time", ""), reverse=True)
items = [i for i in items if i.get("time", "")[:5] >= cutoff or i.get("time", "")[:2] > cutoff[:2]][:1200]
data["news"] = {"updated": datetime.now(TPE).strftime("%Y-%m-%d %H:%M"),
                "items": items, "highlights": highlights(items)}
p.write_text(json.dumps(data, ensure_ascii=False, indent=1))
print("news updated", len(items))
