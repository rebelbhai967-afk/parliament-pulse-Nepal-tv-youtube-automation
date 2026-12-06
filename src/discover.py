import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
import urllib3
from bs4 import BeautifulSoup

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

DIGITAL_URL = "https://digital.parliament.gov.np/baithak"
LEGACY_SOURCES = [
    {
        "id": "national_assembly",
        "house": "National Assembly",
        "url": "https://na.parliament.gov.np/np/videos",
        "host": "https://na.parliament.gov.np",
        "video_prefix": "/np/video/",
        "collection_prefix": "/np/videos/",
    },
    {
        "id": "house_of_representatives",
        "house": "House of Representatives",
        "url": "https://hr.parliament.gov.np/en/videos",
        "host": "https://hr.parliament.gov.np",
        "video_prefix": "/en/video/",
        "collection_prefix": "/en/videos/",
    },
]


def digital_house(text):
    """Classify an official meeting from its earliest explicit House label."""
    value = re.sub(r"\s+", " ", text or "")
    lower = value.lower()
    if "संयुक्त संसद" in value or "संयुक्त समिति" in value or "joint parliament" in lower:
        return ""
    matches = []
    for token, house in (
        ("राष्ट्रिय सभा", "National Assembly"),
        ("national assembly", "National Assembly"),
        ("प्रतिनिधि सभा", "House of Representatives"),
        ("house of representatives", "House of Representatives"),
    ):
        index = value.find(token) if token in value else lower.find(token)
        if index >= 0:
            matches.append((index, house))
    if matches:
        return min(matches, key=lambda item: item[0])[1]
    if "समिति" in value or "committee" in lower:
        return ""
    return ""

def _inspect_digital_candidate(session, headers, candidate):
    full, title, parent_text = candidate
    house = digital_house(" ".join((title, parent_text)))
    if house:
        return full, title, parent_text, house
    try:
        detail = session.get(full, headers=headers, timeout=(5, 12))
        detail.raise_for_status()
        raw_detail = detail.text
        detail_soup = BeautifulSoup(raw_detail, "html.parser")
        for tag in detail_soup(["script", "style", "noscript", "svg"]):
            tag.decompose()
        detail_text = re.sub(r"\s+", " ", detail_soup.get_text(" ", strip=True))
        headings = " ".join(
            x.get_text(" ", strip=True)
            for x in detail_soup.find_all(["h1", "h2", "h3", "title"])
        )
        house = (
            digital_house(headings)
            or digital_house(detail_text[:5000])
            or digital_house(raw_detail[:20000])
        )
        if not title or title == full:
            title = (headings[:220] or (
                detail_soup.title.get_text(" ", strip=True) if detail_soup.title else title
            ))
    except requests.RequestException as exc:
        print(f"WARNING: Could not inspect official meeting page {full}: {exc}", file=sys.stderr)
    return full, title, parent_text, house


def discover_digital(session, headers):
    """Discover classifiable official Digital Parliament meeting pages.

    Inspect a bounded set of recent pages concurrently: the public site can
    rate-limit detail requests, and serially requesting every unknown link can
    stall the entire source-discovery job. The legacy archives remain a
    separate official source family and are merged by the caller.
    """
    response = session.get(DIGITAL_URL, headers=headers, timeout=(10, 35))
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    candidates = []
    seen = set()
    for link in soup.find_all("a", href=True):
        href = link.get("href", "").strip()
        if "/baithak-detail/" not in href:
            continue
        full = urljoin(DIGITAL_URL, href)
        if full in seen:
            continue
        seen.add(full)
        parent_text = link.parent.get_text(" ", strip=True) if link.parent else ""
        title = re.sub(r"\s+", " ", link.get_text(" ", strip=True) or parent_text).strip()
        candidates.append((full, title, parent_text))

    # The page lists recent meetings first. Bound detail-page inspection to
    # avoid a large serial crawl while still checking multiple pages per House.
    candidates = candidates[:120]
    with ThreadPoolExecutor(max_workers=6) as pool:
        inspected = list(pool.map(
            lambda candidate: _inspect_digital_candidate(session, headers, candidate),
            candidates,
        ))

    collections = []
    for full, title, parent_text, house in inspected:
        if not house:
            print(f"WARNING: Skipping unclassified official meeting page: {full}", file=sys.stderr)
            continue
        source_id = "national_assembly" if house == "National Assembly" else "house_of_representatives"
        collections.append({
            "source_id": source_id,
            "house": house,
            "title": re.sub(r"\s+", " ", title or parent_text or house).strip()[:240],
            "url": full,
            "source_index": len(collections),
            "platform": "digital_parliament",
        })
    return collections

def discover_legacy(session, headers):
    """Return successful legacy House archives without discarding partial results."""
    collections = []
    seen = set()
    for source in LEGACY_SOURCES:
        response = None
        last_error = None
        for attempt in range(1, 4):
            try:
                response = session.get(source["url"], headers=headers, timeout=(10, 30))
                response.raise_for_status()
                break
            except requests.RequestException as exc:
                last_error = exc
                print(
                    f"WARNING: {source['house']} legacy source attempt {attempt}/3 failed: {exc}",
                    file=sys.stderr,
                )
                if attempt < 3:
                    time.sleep(attempt * 3)
        if response is None or not response.ok:
            print(
                f"WARNING: No legacy collection results for {source['house']}: {last_error or 'empty response'}",
                file=sys.stderr,
            )
            continue
        soup = BeautifulSoup(response.text, "html.parser")
        source_count = 0
        for link in soup.find_all("a", href=True):
            href = link.get("href", "").strip()
            if not href:
                continue
            full = urljoin(source["host"], href)
            parsed = urlparse(full)
            if parsed.netloc.lower() != urlparse(source["host"]).netloc.lower():
                continue
            if source["collection_prefix"] not in parsed.path or full in seen:
                continue
            seen.add(full)
            collections.append({
                "source_id": source["id"],
                "house": source["house"],
                "title": link.get_text(" ", strip=True),
                "url": full,
                "source_index": len(collections),
                "platform": "legacy_parliament",
            })
            source_count += 1
        if not source_count:
            print(f"WARNING: Legacy archive returned no collection links for {source['house']}.", file=sys.stderr)
    # The National Assembly also publishes a dedicated official video
    # collection page. Keep it as a targeted fallback when the general Nepali
    # archive endpoint is unavailable or returns no collection links.
    na_archive = "https://na.parliament.gov.np/en/videos/National-Assembly-Nepal"
    if not any(item.get("source_id") == "national_assembly" for item in collections):
        collections.append({
            "source_id": "national_assembly",
            "house": "National Assembly",
            "title": "National Assembly official video archive",
            "url": na_archive,
            "source_index": len(collections),
            "platform": "legacy_parliament",
        })
        print("Added targeted official National Assembly video archive fallback.")
    return collections

def discover(output_path):
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "Mozilla/5.0 (compatible; ParliamentPulseNepal/1.0)"}
    session = requests.Session()
    # User-authorized compatibility mode: the official Parliament hosts currently
    # present an incomplete/untrusted chain to GitHub runners. Requests will
    # accept any certificate in this mode; use only for the hard-coded official
    # Parliament hosts below, never for third-party media sources.
    session.verify = False
    session.headers.update(headers)

    # Discover both official source families. Legacy archives remain first
    # preference, but Digital Parliament is also collected as a reserve for a
    # House whose legacy collection pages exist yet expose unusable media.
    collections = discover_legacy(session, headers)
    existing_urls = {item["url"] for item in collections}
    try:
        digital = discover_digital(session, headers)
        for item in digital:
            if item.get("url") in existing_urls:
                continue
            item["source_index"] = len(collections)
            collections.append(item)
            existing_urls.add(item["url"])
    except requests.RequestException as exc:
        print(f"WARNING: Digital Parliament fallback request failed: {exc}", file=sys.stderr)

    required = {source["house"] for source in LEGACY_SOURCES}
    found = {item["house"] for item in collections}
    missing = sorted(required - found)
    if missing:
        raise RuntimeError(
            "Official Parliament discovery could not find both Houses. "
            f"Still missing: {', '.join(missing)}. "
            "Check official archive availability and meeting-page House labels."
        )
    platforms = {item.get("platform") for item in collections}
    platform = next(iter(platforms)) if len(platforms) == 1 else "mixed_official"
    print(f"Using {platform} official sources: {len(collections)} collections.")

    result = {
        "sources": LEGACY_SOURCES,
        "collections": collections,
        "platform": platform,
        "selection_policy": "latest official meeting pages from both Houses; never treat one House as the whole Parliament",
    }
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    houses = sorted({item["house"] for item in collections})
    print(f"Discovered {len(collections)} official collections across: {', '.join(houses)}.")
    for item in collections[:12]:
        print(item["house"], "|", item["title"][:100], "|", item["url"])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python src/discover.py <output_json>")
        raise SystemExit(1)
    discover(sys.argv[1])
