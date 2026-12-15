#!/usr/bin/env python3
"""每小時更新新聞與重點摘要到 data/data.json。"""
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from news import collect, highlights

TPE = timezone(timedelta(hours=8))
p = Path("data/data.json")
data = json.loads(p.read_text())
items = collect()
data["news"] = {"updated": datetime.now(TPE).strftime("%Y-%m-%d %H:%M"),
                "items": items, "highlights": highlights(items)}
p.write_text(json.dumps(data, ensure_ascii=False, indent=1))
print("news updated", len(items))
