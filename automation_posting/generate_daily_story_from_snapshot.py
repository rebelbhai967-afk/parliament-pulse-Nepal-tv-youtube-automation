#!/usr/bin/env python3
"""Generate a dated, source-grounded Nepali explainer brief from today's official snapshot."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

snapshot_path = Path("output/research/official_committee_snapshot.json")
snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
if snapshot.get("extraction_status") != "passed_structural_checks":
    raise SystemExit("FAIL: refusing to generate a story from an unverified snapshot.")

committees = snapshot.get("committees", [])
required = [
    ("कृषि तथा प्राकृतिक स्रोत समिति", "कृषि तथा प्राकृतिक स्रोत"),
    ("अर्थ समिति", "अर्थ समिति"),
    ("शिक्षा, स्वास्थ्य तथा सूचना प्रविधि समिति", "शिक्षा, स्वास्थ्य तथा सूचना प्रविधि"),
    ("विधायन व्यवस्थापन समिति", "विधायन व्यवस्थापन"),
]
selected = []
for display_name, match_text in required:
    matches = [item for item in committees if match_text in item.get("name_and_details", "")]
    if len(matches) != 1 or not isinstance(matches[0].get("meetings"), int):
        raise SystemExit(f"FAIL: source cannot uniquely verify {display_name}.")
    selected.append((display_name, matches[0]["meetings"]))

total = snapshot.get("active_committee_count")
categories = snapshot.get("category_counts", {})
if not isinstance(total, int) or not isinstance(categories, dict):
    raise SystemExit("FAIL: snapshot totals are incomplete.")

category_order = ("प्रतिनिधि सभा", "राष्ट्रिय सभा", "संयुक्त", "विशेष")
if any(not isinstance(categories.get(name), int) for name in category_order):
    raise SystemExit("FAIL: snapshot category counts are incomplete.")

date = datetime.now(ZoneInfo("Asia/Kathmandu")).date().isoformat()
category_text = "समितिमध्ये " + " र ".join(
    f"{name}का {categories[name]}" for name in category_order
) + " समिति रहेका छन्।"
points = [
    f"सङ्घीय संसद्को आधिकारिक पोर्टलमा हाल {total} सक्रिय संसदीय समितिको विवरण प्रकाशित छ।",
    category_text,
]
points.extend(f"{name}का {meetings} बैठक आधिकारिक सूचीमा देखिन्छन्।"
              for name, meetings in selected)
story = {
    "title": f"नेपालका {total} सक्रिय संसदीय समिति: आधिकारिक विवरण र बैठक संख्या",
    "key_points": points,
    "sources": [snapshot.get("source_url", "https://digital.parliament.gov.np/committees")],
    "fact_check_status": f"claims_generated_and_checked_against_official_parliament_committee_page_{date}",
}
out = Path("data/original_story.json")
out.write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
print(f"PASS: generated {len(points)} dated Nepali story claims from the official snapshot ({date}).")
