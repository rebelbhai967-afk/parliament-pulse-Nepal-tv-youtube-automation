import json
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

LONG_W, LONG_H = 1920, 1080
SHORT_W, SHORT_H = 1080, 1920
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


def make_card(path, heading, body, index, total, source_label, size):
    width, height = size
    im = Image.new("RGB", size, BG)
    d = ImageDraw.Draw(im)
    margin = int(width * 0.065)
    d.rounded_rectangle((margin, margin, width-margin, height-margin), radius=32, outline=ACCENT, width=5)
    d.text((margin+35, margin+45), "PARLIAMENT PULSE NEPAL", font=font(max(24, int(width*0.027)), True), fill=ACCENT)
    heading_size = int(width * (0.052 if width > height else 0.065))
    body_size = int(width * (0.036 if width > height else 0.046))
    d.multiline_text((margin+45, int(height*0.25)), "\\n".join(wrap(d, heading, font(heading_size, True), width-2*margin-90)), font=font(heading_size, True), fill=WHITE, spacing=18)
    y = int(height*0.40)
    for line in wrap(d, body, font(body_size), width-2*margin-90):
        d.text((margin+45, y), line, font=font(body_size), fill=WHITE)
        y += int(body_size*1.65)
    footer_y = height - margin - int(height*0.12)
    for line in wrap(d, source_label[:220], font(max(17, int(width*0.017))), width-2*margin-90)[:3]:
        d.text((margin+45, footer_y), line, font=font(max(17, int(width*0.017))), fill=MUTED)
        footer_y += 28
    d.text((width-margin-130, height-margin-65), f"{index}/{total}", font=font(25, True), fill=ACCENT)
    im.save(path, quality=94)


def render(images, output, seconds_each):
    listing = output.with_suffix(".concat.txt")
    with listing.open("w", encoding="utf-8") as f:
        for image in images:
            f.write(f"file '{image.resolve()}'\\n")
            f.write(f"duration {seconds_each}\\n")
        f.write(f"file '{images[-1].resolve()}'\\n")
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
    if not title or len(facts) < 3 or not sources:
        raise SystemExit("Story needs title, at least 3 key_points, and at least 1 source URL.")
    if any(not str(url).startswith("https://") for url in sources):
        raise SystemExit("Every source must be an HTTPS URL.")
    placeholders = ("यहाँ ", "placeholder", "write here", "example fact")
    combined = " ".join([title] + [str(x) for x in facts])
    if any(marker.lower() in combined.lower() for marker in placeholders):
        raise SystemExit("Placeholder story detected. Replace it with verified factual content before rendering.")
    if len(set(str(x).strip() for x in facts)) != len(facts) or any(len(str(x).strip()) < 25 for x in facts):
        raise SystemExit("Each key point must be a distinct, meaningful statement of at least 25 characters.")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    cards = [(title, "सार्वजनिक स्रोतमा आधारित मौलिक व्याख्या। स्रोत र मिति जाँचेर मात्र सार्वजनिक गर्नुहोस्।")]
    cards += [(f"मुख्य तथ्य {i}", str(point)) for i, point in enumerate(facts, 1)]
    cards += [("अब के हेर्ने?", "सम्बन्धित आधिकारिक स्रोतमा नयाँ सूचना र निर्णय जाँच्नुहोस्।")]
    source_label = "स्रोत: " + " | ".join(sources)
    long_images, vertical_images = [], []
    for i, (heading, body) in enumerate(cards, 1):
        wide = out / f"long_card_{i:02d}.jpg"
        tall = out / f"short_card_{i:02d}.jpg"
        make_card(wide, heading, body, i, len(cards), source_label, (LONG_W, LONG_H))
        make_card(tall, heading, body, i, len(cards), source_label, (SHORT_W, SHORT_H))
        long_images.append(wide)
        vertical_images.append(tall)
    render(long_images, out / "original_explainer_long_16x9.mp4", 40)
    render(vertical_images, out / "original_explainer_short_9x16.mp4", 9)
    thumbnail = Image.open(long_images[0]).convert("RGB")
    thumbnail.save(out / "thumbnail_16x9.jpg", quality=92)
    metadata = {
        "title": title[:100],
        "description": "मौलिक व्याख्या। तथ्य तथा थप विवरणका लागि स्रोतहरू हेर्नुहोस्।\\n\\n" + "\\n".join(sources),
        "tags": ["Nepal", "Parliament", "Nepal News", "संसद", "नेपाल"],
        "hashtags": ["#Nepal", "#Parliament", "#NepalNews"],
        "sources": sources
    }
    (out / "publication_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "source_manifest.json").write_text(
        json.dumps({"title": title, "sources": sources, "content_type": "original_graphics", "fact_check_status": story.get("fact_check_status", "not_verified")}, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python automation_posting/render_original_explainer.py STORY.json OUTPUT_DIR")
    main(sys.argv[1], sys.argv[2])
