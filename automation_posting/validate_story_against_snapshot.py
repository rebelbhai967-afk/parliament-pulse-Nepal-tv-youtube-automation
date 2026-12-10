#!/usr/bin/env python3
"""Fail-closed consistency check between the editor story and today's official snapshot."""
import json
import re
from pathlib import Path

story = json.loads(Path("data/original_story.json").read_text(encoding="utf-8"))
snapshot = json.loads(Path("output/research/official_committee_snapshot.json").read_text(encoding="utf-8"))
if snapshot.get("extraction_status") != "passed_structural_checks":
    raise SystemExit("FAIL: official snapshot did not pass extraction checks.")
points = [str(x) for x in story.get("key_points", [])]
joined = " ".join(points)
if snapshot.get("active_committee_count") != 18:
    raise SystemExit("FAIL: expected 18 committees in current official snapshot.")
expected_categories = {"प्रतिनिधि सभा": 10, "राष्ट्रिय सभा": 4, "संयुक्त": 2, "विशेष": 2}
if snapshot.get("category_counts") != expected_categories:
    raise SystemExit("FAIL: official committee category totals differ.")
category_claims = ["प्रतिनिधि सभा", "राष्ट्रिय सभा", "संयुक्त", "विशेष"]
nepali_digits = str.maketrans("0123456789", "०१२३४५६७८९")\nif not all(str(n).translate(nepali_digits) in joined or str(n) in joined for n in expected_categories.values()) or not all(k in joined for k in category_claims):
    raise SystemExit("FAIL: story brief does not state all current committee category totals.")
if not re.search(r"१८", joined):
    raise SystemExit("FAIL: story brief does not state the active committee total (18).")
checks = [
    ("कृषि तथा प्राकृतिक स्रोत समिति", "कृषि तथा प्राकृतिक स्रोत", 19),
    ("अर्थ समिति", "अर्थ समिति", 47),
    ("शिक्षा, स्वास्थ्य तथा सूचना प्रविधि समिति", "शिक्षा, स्वास्थ्य तथा सूचना प्रविधि", None),
    ("विधायन व्यवस्थापन समिति", "विधायन व्यवस्थापन", 54),
]
for claim_name, source_name, fixed in checks:
    matching = [c for c in snapshot["committees"] if source_name in c["name_and_details"]]
    if len(matching) != 1:
        raise SystemExit(f"FAIL: could not uniquely match {claim_name} in official snapshot.")
    actual = matching[0]["meetings"]
    if fixed is not None and actual != fixed:
        raise SystemExit(f"FAIL: editorial expected value for {claim_name} ({fixed}) differs from source ({actual}).")
    if not any(claim_name in p and re.search(rf"\\b{actual}\\b", p) for p in points):
        # Nepali digits are used in the published brief.
        nepali = str.maketrans("0123456789", "०१२३४५६७८९")
        if not any(claim_name in p and str(actual).translate(nepali) in p for p in points):
            raise SystemExit(f"FAIL: story brief meeting count for {claim_name} does not match source ({actual}).")
print("PASS: story committee totals and selected meeting counts match today's official snapshot.")
