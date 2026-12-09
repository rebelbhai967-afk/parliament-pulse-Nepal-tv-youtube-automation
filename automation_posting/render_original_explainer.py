import json
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
BG = (12, 22, 38)
WHITE = (245, 247, 250)
MUTED = (180, 194, 210)
ACCENT = (36, 170, 140)


def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for name in candidates:
        if Path(name).exists():
            return ImageFont.truetype(name, size)
    return ImageFont.load_default()


def wrap(draw, text, fnt, width):
    words, lines, line = str(text).split(), [], ""
    for word in words:
        candidate = (line + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=fnt)[2] <= width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def make_card(path, heading, body, index, total, source_label):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((90, 90, W-90, H-90), radius=36, outline=ACCENT, width=5)
    d.text((150, 145), "PARLIAMENT PULSE NEPAL", font=font(34, True), fill=ACCENT)
    d.text((150, 225), heading, font=font(62, True), fill=WHITE)
    y = 360
    for line in wrap(d, body, font(43), W-320):
        d.text((160, y), line, font=font(43), fill=WHITE)
        y += 72
    d.text((155, H-190), source_label[:110], font=font(25), fill=MUTED)
    d.text((W-300, H-145), f"{index}/{total}", font=font(28, True), fill=ACCENT)
    im.save(path, quality=95)


def render(images, output, seconds_each):
    listing = output.with_suffix(".concat.txt")
    with listing.open("w", encoding="utf-8") as f:
        for image in images:
            f.write(f"file '{image.resolve()}'\n")
            f.write(f"duration {seconds_each}\n")
        f.write(f"file '{images[-1].resolve()}'\n")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
        "-vf", "format=yuv420p", "-r", "30", "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "23", "-an", str(output)
    ], check=True, capture_output=True, text=True)


def main(story_path, output_dir):
    story = json.loads(Path(story_path).read_text(encoding="utf-8"))
    title = str(story.get("title", "")).strip()
    facts = story.get("key_points", [])
    sources = story.get("sources", [])
    if not title or len(facts) < 3 or len(sources) < 1:
        raise SystemExit("Story needs title, at least 3 key_points, and at least 1 source URL.")
    if any(not str(url).startswith("https://") for url in sources):
        raise SystemExit("Every source must be an HTTPS URL.")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    cards = [(title, "An original explainer based on the cited public sources.")]
    cards += [(f"KEY POINT {i}", str(point)) for i, point in enumerate(facts, 1)]
    cards += [("WHAT TO WATCH NEXT", "Follow the cited official sources for updates. Verify new developments before sharing.")]
    image_paths = []
    for i, (heading, body) in enumerate(cards, 1):
        p = out / f"card_{i:02d}.jpg"
        make_card(p, heading, body, i, len(cards), "Sources: " + " | ".join(sources))
        image_paths.append(p)
    # Original motion-graphics cards only: no downloaded parliamentary footage,
    # third-party clips, music, or subtitle overlays are used.
    render(image_paths, out / "original_explainer_long.mp4", 18)
    render(image_paths, out / "original_explainer_short.mp4", max(4, 45 // len(image_paths)))
    (out / "source_manifest.json").write_text(
        json.dumps({"title": title, "sources": sources, "content_type": "original_graphics"}, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python automation_posting/render_original_explainer.py STORY.json OUTPUT_DIR")
    main(sys.argv[1], sys.argv[2])
