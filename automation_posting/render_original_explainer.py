import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, ImageDraw, ImageFont

LONG_W, LONG_H = 1920, 1080
SHORT_W, SHORT_H = 1080, 1920
BG = (12, 22, 38)
WHITE = (245, 247, 250)
MUTED = (180, 194, 210)
ACCENT = (36, 170, 140)


def font(size, bold=False):
    # Resolve an installed Devanagari-capable font instead of silently falling
    # back to DejaVu Sans (which does not contain the required Nepali glyphs).
    style = "Bold" if bold else "Regular"
    try:
        match = subprocess.run(
            ["fc-match", "-f", "%{file}", f"Noto Sans Devanagari:style={style}"],
            check=True, capture_output=True, text=True
        ).stdout.strip()
        if match and Path(match).is_file():
            return ImageFont.truetype(match, size)
    except (FileNotFoundError, subprocess.CalledProcessError):
        pass
    candidates = [
        f"/usr/share/fonts/truetype/noto/NotoSansDevanagari-{style}.ttf",
        f"/usr/share/fonts/opentype/noto/NotoSansDevanagari-{style}.ttf",
    ]
    for name in candidates:
        if Path(name).is_file():
            return ImageFont.truetype(name, size)
    raise RuntimeError("Noto Sans Devanagari is required; install fonts-noto-core and fontconfig.")


def wrap(draw, text, fnt, width):
    words, lines, line = str(text).split(), [], ""
    for word in words:
        candidate = (line + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=fnt)[2] <= width:
            line = candidate
        else:
            if line:
                lines.append(line)
            # Split exceptionally long tokens (such as URLs) by character.
            if draw.textbbox((0, 0), word, font=fnt)[2] > width:
                chunk = ""
                for char in word:
                    test = chunk + char
                    if chunk and draw.textbbox((0, 0), test, font=fnt)[2] > width:
                        lines.append(chunk)
                        chunk = char
                    else:
                        chunk = test
                line = chunk
            else:
                line = word
    if line:
        lines.append(line)
    return lines


def fit_text(draw, text, start_size, min_size, width, max_height, bold=False, spacing=12):
    size = start_size
    while size >= min_size:
        fnt = font(size, bold)
        lines = wrap(draw, text, fnt, width)
        bbox = draw.multiline_textbbox((0, 0), "\n".join(lines), font=fnt, spacing=spacing)
        if bbox[3] - bbox[1] <= max_height:
            return fnt, lines, bbox
        size -= 4
    fnt = font(min_size, bold)
    lines = wrap(draw, text, fnt, width)
    return fnt, lines, draw.multiline_textbbox((0, 0), "\n".join(lines), font=fnt, spacing=spacing)


def make_card(path, heading, body, index, total, source_label, size):
    width, height = size
    im = Image.new("RGB", size, BG)
    d = ImageDraw.Draw(im)
    margin = int(width * 0.065)
    d.rounded_rectangle((margin, margin, width-margin, height-margin), radius=32, outline=ACCENT, width=5)

    brand_font = font(max(24, int(width * 0.027)), True)
    d.text((margin+35, margin+45), "PARLIAMENT PULSE NEPAL", font=brand_font, fill=ACCENT)

    x = margin + 45
    text_width = width - 2 * margin - 90
    heading_y = int(height * (0.22 if width > height else 0.20))
    footer_y = height - margin - int(height * 0.12)
    footer_font = font(max(17, int(width * 0.017)))
    footer_lines = wrap(d, source_label, footer_font, text_width)[:2]
    footer_height = max(1, len(footer_lines)) * 30
    body_bottom = footer_y - footer_height - 45

    heading_max_height = int(height * (0.23 if width > height else 0.19))
    heading_font, heading_lines, heading_bbox = fit_text(
        d, heading, int(width * (0.050 if width > height else 0.063)),
        int(width * (0.034 if width > height else 0.043)),
        text_width, heading_max_height, bold=True, spacing=12
    )
    heading_text = "\n".join(heading_lines)
    d.multiline_text((x, heading_y), heading_text, font=heading_font, fill=WHITE, spacing=12)
    heading_bottom = heading_y + heading_bbox[3] - heading_bbox[1]

    body_y = max(int(height * (0.44 if width > height else 0.42)), heading_bottom + 48)
    body_max_height = max(80, body_bottom - body_y)
    body_font, body_lines, _ = fit_text(
        d, body, int(width * (0.034 if width > height else 0.044)),
        int(width * (0.024 if width > height else 0.030)),
        text_width, body_max_height, bold=False, spacing=10
    )
    d.multiline_text((x, body_y), "\n".join(body_lines), font=body_font, fill=WHITE, spacing=10)

    y = footer_y
    for line in footer_lines:
        d.text((x, y), line, font=footer_font, fill=MUTED)
        y += 30
    d.text((width-margin-130, height-margin-65), f"{index}/{total}", font=font(25, True), fill=ACCENT)
    im.save(path, quality=94)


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
    # Keep the complete source URL in metadata; show a readable domain on cards.
    source_domains = [urlparse(str(url)).netloc or str(url) for url in sources]
    source_label = "स्रोत: " + " | ".join(source_domains)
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
    Image.open(long_images[0]).convert("RGB").save(out / "thumbnail_16x9.jpg", quality=92)
    metadata = {
        "title": title[:100],
        "description": "मौलिक व्याख्या। तथ्य तथा थप विवरणका लागि स्रोतहरू हेर्नुहोस्।\n\n" + "\n".join(sources),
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
