import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def run_upload(video, item, client_secret, token, privacy, publish_at):
    command = [
        sys.executable, "src/youtube_upload.py", str(video),
        "--title", str(item.get("title", "")),
        "--description", str(item.get("description", "")),
        "--tags", ",".join(item.get("tags", [])),
        "--privacy", privacy,
        "--client-secret", client_secret,
        "--token", token,
    ]
    if publish_at:
        command += ["--publish-at", publish_at]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    marker = "=== YouTube Upload Result ==="
    output = result.stdout or ""
    if marker not in output:
        raise RuntimeError(f"YouTube upload returned no API result for {video}")
    raw = output.split(marker, 1)[1].strip()
    try:
        response = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Could not parse YouTube upload response for {video}: {exc}") from exc
    return response



def validate_publish_at(publish_at):
    """Require a timezone-aware future timestamp before scheduling on YouTube."""
    if not publish_at:
        return
    try:
        scheduled = datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(
            "--publish-at must be an ISO-8601/RFC3339 timestamp, for example 2026-12-06T14:15:00Z"
        ) from exc
    if scheduled.tzinfo is None or scheduled.utcoffset() is None:
        raise ValueError("--publish-at must include a timezone, such as Z or +05:45.")
    if scheduled <= datetime.now(timezone.utc):
        raise ValueError(f"--publish-at must be in the future; received {publish_at}.")

def main(masters, metadata_dir, client_secret, token, privacy, kind, publish_at, only_index=None, dry_run=False):
    validate_publish_at(publish_at)
    masters = Path(masters)
    metadata_dir = Path(metadata_dir)
    items = json.loads((metadata_dir / f"{kind}_metadata.json").read_text(encoding="utf-8"))
    if only_index is not None:
        items = [item for item in items if int(item.get("index", 0)) == only_index]
        if not items:
            raise RuntimeError(f"No {kind} metadata item found for index {only_index}")

    results = []
    for item in items:
        index = int(item["index"])
        video = masters / f"{kind}_{index:02d}.mp4"
        if not video.exists():
            raise FileNotFoundError(video)

        print(f"\n=== YouTube {kind.upper()} {index:02d} ===")
        if dry_run:
            response = {}
            status = "dry_run_validated_not_uploaded"
            print(f"DRY RUN: would schedule {video} at {publish_at or 'immediately'} (privacy={privacy})")
        else:
            response = run_upload(video, item, client_secret, token, privacy, publish_at)
            status = "uploaded_private_scheduled" if publish_at else "uploaded"
        results.append({
            "index": index,
            "video": str(video),
            "status": status,
            "youtube_video_id": response.get("id"),
            "youtube_url": (
                f"https://www.youtube.com/watch?v={response.get('id')}"
                if response.get("id") else ""
            ),
            "publish_at": publish_at or "",
        })

    (masters / f"youtube_{kind}_upload_report.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    action = "Validated (no uploads)" if dry_run else "Uploaded"
    print(f"{action}: {len(results)} {kind} videos.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("masters")
    parser.add_argument("metadata_dir")
    parser.add_argument("--client-secret", default="client_secret.json")
    parser.add_argument("--token", default="token.json")
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    parser.add_argument("--kind", choices=["long", "short"], required=True)
    parser.add_argument("--publish-at", default="")
    parser.add_argument("--index", type=int, default=None, help="Upload only this numbered Long/Short item")
    parser.add_argument("--dry-run", action="store_true", help="Validate selected files and schedule without contacting YouTube")
    args = parser.parse_args()
    main(args.masters, args.metadata_dir, args.client_secret, args.token, args.privacy, args.kind, args.publish_at, args.index, args.dry_run)
