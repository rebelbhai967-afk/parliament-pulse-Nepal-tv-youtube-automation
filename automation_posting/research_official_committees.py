#!/usr/bin/env python3
"""Fetch and extract committee facts from the official Federal Parliament page.

Fail-closed: this script only records data visible in official committee links.
It never downloads or republishes Parliament media.
"""
from __future__ import annotations
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

URL = "https://digital.parliament.gov.np/committees"
UA = "Mozilla/5.0 (compatible; ParliamentPulseResearch/1.0)"

class CommitteeParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_anchor = False
        self.anchor_href = ""
        self.anchor_text = []
        self.links = []
        self.all_text = []
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            attrs = dict(attrs)
            self.in_anchor = True
            self.anchor_href = attrs.get("href", "")
            self.anchor_text = []
    def handle_endtag(self, tag):
        if tag.lower() == "a" and self.in_anchor:
            text = " ".join("".join(self.anchor_text).split())
            if text:
                self.links.append((self.anchor_href, text))
            self.in_anchor = False
    def handle_data(self, data):
        clean = " ".join(data.split())
        if clean:
            self.all_text.append(clean)
            if self.in_anchor:
                self.anchor_text.append(data)

def main():
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as response:
        if response.status != 200:
            raise SystemExit(f"Official source returned HTTP {response.status}")
        html = response.read(10_000_000).decode(
            response.headers.get_content_charset() or "utf-8", errors="replace"
        )
    parser = CommitteeParser()
    parser.feed(html)
    page_text = " ".join(parser.all_text)
    # The page exposes each committee as a link/card containing a meeting count.
    candidates = []
    for href, label in parser.links:
        if "बैठक" not in label or not any(
            term in label for term in ("प्रतिनिधि सभा", "राष्ट्रिय सभा", "संयुक्त", "विशेष")
        ):
            continue
        match = re.search(r"(\d+)\s*बैठक", label)
        if not match:
            continue
        category = next((name for name in
            ("प्रतिनिधि सभा", "राष्ट्रिय सभा", "संयुक्त", "विशेष")
            if name in label), "अज्ञात")
        candidates.append({
            "name_and_details": label,
            "href": href,
            "category": category,
            "meetings": int(match.group(1)),
        })
    # Deduplicate cards by URL; reject ambiguous/incomplete page layouts.
    unique = {}
    for item in candidates:
        key = item["href"] or item["name_and_details"]
        unique[key] = item
    committees = list(unique.values())
    if len(committees) != 18:
        raise SystemExit(
            f"FAIL CLOSED: expected 18 committee cards, extracted {len(committees)}. "
            "No story brief was changed."
        )
    counts = {name: sum(x["category"] == name for x in committees)
              for name in ("प्रतिनिधि सभा", "राष्ट्रिय सभा", "संयुक्त", "विशेष")}
    expected = {"प्रतिनिधि सभा": 10, "राष्ट्रिय सभा": 4, "संयुक्त": 2, "विशेष": 2}
    if counts != expected:
        raise SystemExit(f"FAIL CLOSED: committee category counts differ: {counts}")
    date = datetime.now(ZoneInfo("Asia/Kathmandu")).date().isoformat()
    snapshot = {
        "source_url": URL,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "retrieved_date_nepal": date,
        "active_committee_count": len(committees),
        "category_counts": counts,
        "committees": committees,
        "extraction_status": "passed_structural_checks",
        "note": "Extracted from public official HTML; each fact still requires source-level editorial review."
    }
    out = Path("output/research")
    out.mkdir(parents=True, exist_ok=True)
    (out / "official_committee_snapshot.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"PASS: extracted {len(committees)} official committee cards; categories={counts}")

if __name__ == "__main__":
    main()
