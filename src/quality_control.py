import json
import subprocess
import sys
import re
from pathlib import Path


def probe_duration(path):
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {path}")
    return float(result.stdout.strip())


def check_video(path, minimum, maximum, expected_width=None, expected_height=None):
    if not path.exists() or path.stat().st_size < 10_000:
        raise RuntimeError(f"Missing or suspiciously small video: {path}")
    duration = probe_duration(path)
    if not minimum <= duration <= maximum:
        raise RuntimeError(
            f"Rendered duration outside rule: {path.name} = {duration:.1f}s "
            f"(expected {minimum}-{maximum}s)"
        )
    if expected_width and expected_height:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height",
                "-of", "csv=s=x:p=0",
                str(path),
            ],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            raise RuntimeError(f"ffprobe dimensions failed: {path}")
        dimensions = result.stdout.strip()
        expected = f"{expected_width}x{expected_height}"
        if dimensions != expected:
            raise RuntimeError(
                f"Wrong dimensions: {path.name} = {dimensions}, expected {expected}"
            )
    return duration


def has_audio(path):
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "a:0",
            "-show_entries", "stream=codec_name",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True, text=True
    )
    return result.returncode == 0 and bool(result.stdout.strip())




def max_silence_seconds(path):
    result = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-i", str(path),
            "-af", "silencedetect=noise=-35dB:d=5",
            "-f", "null", "-"
        ],
        capture_output=True,
        text=True,
    )
    output = (result.stdout or "") + (result.stderr or "")
    import re
    durations = []
    for match in re.finditer(r"silence_duration:\s*([0-9.]+)", output):
        durations.append(float(match.group(1)))
    return max(durations, default=0.0)


def clean_list(values):
    return {
        str(v).strip().lower()
        for v in values
        if str(v).strip()
    }


def main(selection_path, masters_dir, thumbnails_dir):
    selection = json.loads(Path(selection_path).read_text(encoding="utf-8"))
    masters = Path(masters_dir)
    thumbs = Path(thumbnails_dir)

    longs = selection.get("long_stories", [])
    shorts = selection.get("short_stories", [])

    errors = []


    if len(longs) != 2:
        errors.append(f"Expected exactly 2 long stories, found {len(longs)}")
    if len(shorts) != 2:
        errors.append(f"Expected exactly 2 short stories, found {len(shorts)}")

    long_speakers = set()
    short_speakers = set()
    long_houses = set()
    generic_speakers = {
        "", "zero hour", "special hour", "jawaf", "prastav prastut",
        "download on app store", "download on the app store", "get it on google play",
        "get it on google play store", "app store", "google play", "download on play store", "download on the play store",
        "get it on play store", "get it on the play store", "play store", "watch on youtube",
        "ninrnayartha prastut", "nirdeshan", "samjhauta pes", "summary",
        "first meeting", "meeting", "sammananiye sabhamukh", "video",
        "watch video", "pratibedan pes", "pratibedhan pes", "national anthem",
        "bidhyak prastut", "सम्माननीय अध्यक्ष", "शून्य समय",
    }
    used_long_sources = set()
    used_short_sources = set()

    for i, story in enumerate(longs, 1):
        hook = story.get("opening_hook") or {}
        if not hook.get("text"):
            errors.append(f"Long {i}: missing opening hook")
        if float(hook.get("score", 0)) < 0:
            errors.append(f"Long {i}: invalid hook score")
        path = masters / f"long_{i:02d}.mp4"
        try:
            duration = check_video(path, 181, 600, 1920, 1080)
            if not has_audio(path):
                errors.append(f"Long {i}: rendered master has no audio stream")
            print(f"LONG {i:02d}: {duration:.1f}s OK")
        except Exception as exc:
            errors.append(str(exc))

        speakers = clean_list(story.get("speakers", []))
        if any(s in generic_speakers for s in speakers):
            errors.append(f"Long {i}: generic speaker attribution is not allowed")
        long_speakers.update(speakers)
        long_houses.update(clean_list(story.get("houses", [])))
        for piece in story.get("pieces", []):
            source = str(piece.get("video", piece.get("source_video", ""))).strip()
            if source:
                used_long_sources.add(source)

        thumb = thumbs / f"long_{i:02d}.jpg"
        if not thumb.exists() or thumb.stat().st_size < 5_000:
            errors.append(f"Missing thumbnail: {thumb}")

    for i, story in enumerate(shorts, 1):
        path = masters / f"short_{i:02d}.mp4"
        try:
            duration = check_video(path, 1, 89.999, 1080, 1920)
            if not has_audio(path):
                errors.append(f"Short {i}: rendered master has no audio stream")
            silence = max_silence_seconds(path)
            if silence > 5.0:
                errors.append(
                    f"Short {i}: continuous silence is too long ({silence:.1f}s); "
                    "select/render a tighter speech window"
                )
            print(f"SHORT {i:02d}: {duration:.1f}s OK; max silence {silence:.1f}s")
        except Exception as exc:
            errors.append(str(exc))

        hook = story.get("opening_hook") or {}
        if not hook.get("text"):
            errors.append(f"Short {i}: missing opening hook")

        speaker = str(story.get("speaker", "")).strip()
        if speaker:
            if speaker.lower() in generic_speakers:
                errors.append(f"Short {i}: generic speaker attribution is not allowed")
            short_speakers.add(speaker.lower())
        # Missing speaker is acceptable when the official Parliament page does
        # not expose a verified member name; the editorial review queue flags it.

        source = str(
            story.get("video", story.get("source_video", ""))
        ).strip()
        if source:
            used_short_sources.add(source)

        thumb = thumbs / f"short_{i:02d}.jpg"
        if not thumb.exists() or thumb.stat().st_size < 5_000:
            errors.append(f"Missing thumbnail: {thumb}")

    if len(long_houses & {"national assembly", "house of representatives"}) >= 1 and len(long_houses) >= 2:
        if len(long_houses & {"national assembly", "house of representatives"}) < 2:
            errors.append("Long stories should cover both National Assembly and House of Representatives when both have eligible named-speaker sources.")
    if len(used_short_sources) < min(2, len(shorts)):
        errors.append(
            f"Short-source diversity is low: {len(used_short_sources)} unique sources"
        )
    if len(used_long_sources) < min(2, len(longs)):
        errors.append(
            f"Long-source diversity is low: {len(used_long_sources)} unique sources"
        )

    overlap_sources = used_long_sources & used_short_sources
    if overlap_sources:
        errors.append(
            "Short/Long source overlap detected: " + ", ".join(sorted(overlap_sources)[:10])
        )

    duplicate_speakers = [
        s for s in short_speakers
        if s in long_speakers and s not in {"", "parliament", "nepal parliament"}
    ]
    if duplicate_speakers:
        print(
            "NOTICE: speakers appear in both long and short pools: "
            + ", ".join(sorted(duplicate_speakers)[:10])
        )

    if errors:
        print("")
        print("QUALITY CONTROL FAILED")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)

    report = {
        # "passed" refers only to technical/structural checks below. It does
        # not certify that Whisper's English translation preserves Nepali meaning.
        "status": "technical_checks_passed",
        "technical_checks_passed": True,
        "subtitles_enabled": False,
        "publication_ready": False,
        "long_count": len(longs),
        "short_count": len(shorts),
        "unique_long_speakers": len(long_speakers),
        "unique_short_speakers": len(short_speakers),
        "unique_long_sources": len(used_long_sources),
        "unique_short_sources": len(used_short_sources),
    }
    report_path = masters / "quality_control_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("")
    print("TECHNICAL QC PASSED; SUBTITLES DISABLED")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 4:
        main(*sys.argv[1:])
    else:
        raise SystemExit(
            "Usage: python src/quality_control.py <selection_json> <masters_dir> <thumbnails_dir>"
        )
