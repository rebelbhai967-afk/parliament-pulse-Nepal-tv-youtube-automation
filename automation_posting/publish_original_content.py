#!/usr/bin/env python3
"""Publish the original daily Parliament Pulse videos to the authorized YouTube channel.

Requires YOUTUBE_CLIENT_SECRET_JSON, YOUTUBE_TOKEN_JSON and
EXPECTED_YOUTUBE_CHANNEL_ID in the GitHub Actions environment.
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def required_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Required GitHub Actions secret/variable is missing: {name}")
    return value


def write_json_env(name, path):
    raw = required_env(name)
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{name} must contain valid JSON.") from exc
    Path(path).write_text(json.dumps(parsed), encoding="utf-8")


def load_credentials():
    write_json_env("YOUTUBE_CLIENT_SECRET_JSON", "client_secret.json")
    write_json_env("YOUTUBE_TOKEN_JSON", "token.json")
    creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        Path("token.json").write_text(creds.to_json(), encoding="utf-8")
    if not creds.valid:
        raise RuntimeError("YouTube OAuth token is invalid/expired. Re-authorize once with both required scopes.")
    return creds


def channel_id(youtube):
    response = youtube.channels().list(part="id,snippet", mine=True).execute()
    items = response.get("items", [])
    if len(items) != 1:
        raise RuntimeError(f"Expected exactly one authorized YouTube channel; found {len(items)}.")
    return items[0]["id"]


def stable_marker(manifest, kind):
    canonical = json.dumps(manifest, ensure_ascii=False, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()[:20].upper()
    return f"PPNAUTO{digest}{kind.upper()}"


def find_existing(youtube, marker):
    response = youtube.search().list(
        part="id", forMine=True, type="video", q=marker, maxResults=10
    ).execute()
    matches = [x.get("id", {}).get("videoId") for x in response.get("items", [])]
    matches = [x for x in matches if x]
    if len(matches) > 1:
        raise RuntimeError(f"Multiple existing uploads found for idempotency marker {marker}: {matches}")
    return matches[0] if matches else None


def upload_or_reuse(youtube, video_path, title, description, tags, marker, thumbnail=None):
    existing = find_existing(youtube, marker)
    if existing:
        print(f"Already uploaded; reusing YouTube video {existing} ({marker}).")
        return existing
    path = Path(video_path)
    if not path.is_file() or path.stat().st_size < 100_000:
        raise RuntimeError(f"Missing or implausibly small video file: {path}")
    body = {
        "snippet": {
            "title": title[:100],
            "description": (description + "\n\n" + marker)[:5000],
            "tags": (tags + [marker])[:500],
            "categoryId": "25",
            "defaultLanguage": "ne",
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(path), chunksize=8 * 1024 * 1024,
                                   resumable=True, mimetype="video/mp4"),
    )
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"{path.name}: {int(status.progress() * 100)}% uploaded")
    video_id = response["id"]
    if thumbnail and Path(thumbnail).is_file():
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(thumbnail, mimetype="image/jpeg"),
        ).execute()
    return video_id


def main():
    root = Path("output/original-content")
    meta = json.loads((root / "publication_metadata.json").read_text(encoding="utf-8"))
    manifest = json.loads((root / "source_manifest.json").read_text(encoding="utf-8"))
    if manifest.get("content_type") != "original_graphics":
        raise RuntimeError("Refusing to publish: source manifest is not original graphics content.")
    if not str(manifest.get("fact_check_status", "")).startswith("claims_generated_and_checked_against_official_parliament_committee_page_"):
        raise RuntimeError("Refusing to publish: official-source fact-check marker is missing.")
    if not meta.get("title") or not meta.get("sources") or any(not str(u).startswith("https://") for u in meta["sources"]):
        raise RuntimeError("Refusing to publish: metadata title or HTTPS sources are missing.")
    if meta.get("title") != manifest.get("title") or meta.get("sources") != manifest.get("sources"):
        raise RuntimeError("Refusing to publish: metadata and source manifest do not match.")
    expected = required_env("EXPECTED_YOUTUBE_CHANNEL_ID")
    creds = load_credentials()
    youtube = build("youtube", "v3", credentials=creds)
    actual = channel_id(youtube)
    if actual != expected:
        raise RuntimeError(f"Authorized YouTube channel mismatch: expected {expected}, got {actual}. Nothing uploaded.")
    print(f"Verified authorized YouTube channel: {actual}")

    jobs = [
        ("long", root / "original_explainer_long_16x9.mp4",
         meta["title"] + " | पूर्ण व्याख्या", root / "thumbnail_16x9.jpg"),
        ("short", root / "original_explainer_short_9x16.mp4",
         meta["title"] + " | छोटो सार", None),
    ]
    results = []
    for kind, video, title, thumbnail in jobs:
        marker = stable_marker(manifest, kind)
        video_id = upload_or_reuse(youtube, video, title, meta.get("description", ""),
                                   list(meta.get("tags", [])) + list(meta.get("hashtags", [])),
                                   marker, str(thumbnail) if thumbnail else None)
        results.append({"kind": kind, "video_id": video_id,
                        "url": f"https://www.youtube.com/watch?v={video_id}", "marker": marker})
        print(f"Published {kind}: https://www.youtube.com/watch?v={video_id}")
    (root / "youtube_upload_report.json").write_text(
        json.dumps({"channel_id": actual, "results": results}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"AUTOMATIC YOUTUBE PUBLISH FAILED: {exc}", file=sys.stderr)
        raise
