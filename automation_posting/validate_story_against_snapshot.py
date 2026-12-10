#!/usr/bin/env python3
"""Fail-closed consistency check between the editor story and today's official snapshot."""
import json
from pathlib import Path

story = json.loads(Path("data/original_story.json").read_text(encoding="utf-8"))
snapshot = json.loads(Path("output/research/official_committee_snapshot.json").read_text(encoding="utf-8"))
if snapshot.get("extraction_status") != "passed_structural_checks":
    raise SystemExit("FAIL: official snapshot did not pass extraction checks.")

points = [str(x) for x in story.get("key_points", [])]
digits = str.maketrans("0123456789", "०१२३४५६७८९")

def has_number(text, number):
    return str(number) in text or str(number).translate(digits) in text

active_total = snapshot.get("active_committee_count")
if not isinstance(active_total, int):
    raise SystemExit("FAIL: official snapshot has no valid active committee total.")
if not any("समिति" in point and has_number(point, active_total) for point in points):
    raise SystemExit(f"FAIL: story does not state the current active committee total ({active_total}).")

category_counts = snapshot.get("category_counts")
if not isinstance(category_counts, dict) or not category_counts:
    raise SystemExit("FAIL: official snapshot has no category counts.")
for category, count in category_counts.items():
    if not isinstance(count, int):
        raise SystemExit(f"FAIL: invalid official category count for {category}.")
    if not any(category in point and has_number(point, count) for point in points):
        raise SystemExit(f"FAIL: story category count for {category} does not match today's snapshot ({count}).")

# These are editorially selected committees; the source snapshot, not yesterday's
# hard-coded figures, is authoritative for their current meeting totals.
checks = [
    ("कृषि तथा प्राकृतिक स्रोत समिति", "कृषि तथा प्राकृतिक स्रोत"),
    ("अर्थ समिति", "अर्थ समिति"),
    ("शिक्षा, स्वास्थ्य तथा सूचना प्रविधि समिति", "शिक्षा, स्वास्थ्य तथा सूचना प्रविधि"),
    ("विधायन व्यवस्थापन समिति", "विधायन व्यवस्थापन"),
]
committees = snapshot.get("committees", [])
for claim_name, source_name in checks:
    matching = [c for c in committees if source_name in c.get("name_and_details", "")]
    if len(matching) != 1:
        raise SystemExit(f"FAIL: could not uniquely match {claim_name} in official snapshot.")
    actual = matching[0].get("meetings")
    if not isinstance(actual, int):
        raise SystemExit(f"FAIL: official meeting count is invalid for {claim_name}.")
    if not any(claim_name in point and has_number(point, actual) for point in points):
        raise SystemExit(f"FAIL: story meeting count for {claim_name} does not match today's snapshot ({actual}).")

print("PASS: story totals, category counts, and selected committee meeting counts match today's official snapshot.")
