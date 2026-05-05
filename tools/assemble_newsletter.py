"""
Step 6: Assemble Newsletter
Combines all parts into a final branded HTML email + plain-text fallback.
Output: output/newsletter_{date}.html, output/newsletter_{date}.txt, output/brief_{date}.json
"""

import argparse
import base64
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from io import BytesIO

import html2text
import jinja2
import premailer
from dotenv import load_dotenv

load_dotenv()

BRAND_FILE = Path("brand_config.json")
BRIEF_FILE = Path(".tmp/brief.json")
SECTIONS_FILE = Path(".tmp/sections.json")
HERO_FILE = Path(".tmp/hero.png")
CHARTS_DIR = Path(".tmp/charts")
STAT_CALLOUTS_FILE = Path(".tmp/stat_callouts.json")
TEMPLATE_FILE = Path("tools/templates/newsletter.html")
OUTPUT_DIR = Path("output")

SIZE_WARN_BYTES = 90 * 1024  # 90KB — warn before Gmail's 102KB clip limit


def detect_mime(data: bytes) -> str:
    """Detect image MIME type from magic bytes."""
    if data[:2] == b"\xff\xd8":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/png"  # safe fallback


def to_data_uri(data: bytes) -> str:
    """Return a complete data URI string with the correct MIME type."""
    mime = detect_mime(data)
    b64 = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{b64}"


def compress_to_jpeg(image_bytes: bytes, quality: int = 72) -> bytes:
    """Compress image to JPEG. Returns original bytes if PIL unavailable."""
    try:
        from PIL import Image
        img = Image.open(BytesIO(image_bytes)).convert("RGB")
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        compressed = buf.getvalue()
        if len(compressed) < len(image_bytes):
            print(f"    {len(image_bytes)//1024}KB -> {len(compressed)//1024}KB JPEG")
            return compressed
    except ImportError:
        pass
    return image_bytes


def run(subject: str, date: str) -> None:
    for f in (BRAND_FILE, BRIEF_FILE, SECTIONS_FILE, TEMPLATE_FILE):
        if not f.exists():
            print(f"ERROR: Required file missing: {f}", file=sys.stderr)
            sys.exit(1)

    OUTPUT_DIR.mkdir(exist_ok=True)

    with open(BRAND_FILE, encoding="utf-8") as f:
        brand = json.load(f)
    with open(BRIEF_FILE, encoding="utf-8") as f:
        brief = json.load(f)
    with open(SECTIONS_FILE, encoding="utf-8") as f:
        sections = json.load(f)

    stat_callouts = []
    if STAT_CALLOUTS_FILE.exists():
        with open(STAT_CALLOUTS_FILE, encoding="utf-8") as f:
            stat_callouts = json.load(f)

    # ── Logo: flatten onto navy background → JPEG ──────────────────────────
    logo_path = Path(brand["logo_file"])
    if not logo_path.exists():
        print(f"ERROR: Logo not found at {logo_path}", file=sys.stderr)
        sys.exit(1)
    try:
        from PIL import Image
        NAVY_RGB = (10, 35, 66)  # #0A2342
        logo_img = Image.open(logo_path).convert("RGBA")
        logo_img.thumbnail((200, 200), Image.LANCZOS)
        bg = Image.new("RGB", logo_img.size, NAVY_RGB)
        bg.paste(logo_img, mask=logo_img.split()[3])
        buf = BytesIO()
        bg.save(buf, format="JPEG", quality=85, optimize=True)
        logo_bytes = buf.getvalue()
        print(f"  Logo: {len(logo_bytes)//1024}KB JPEG")
    except ImportError:
        logo_bytes = logo_path.read_bytes()
    logo_src = to_data_uri(logo_bytes)

    # ── Hero image ─────────────────────────────────────────────────────────
    hero_fallback = brief.get("hero_fallback", True)
    hero_src = ""
    if not hero_fallback and HERO_FILE.exists():
        hero_bytes = compress_to_jpeg(HERO_FILE.read_bytes(), quality=78)
        hero_src = to_data_uri(hero_bytes)
        print(f"  Hero: {len(hero_bytes)//1024}KB")
    else:
        hero_fallback = True

    # ── Charts ─────────────────────────────────────────────────────────────
    chart_srcs = []
    if CHARTS_DIR.exists():
        for chart_path in sorted(CHARTS_DIR.glob("chart_*.png")):
            chart_bytes = compress_to_jpeg(chart_path.read_bytes(), quality=80)
            chart_srcs.append(to_data_uri(chart_bytes))
            print(f"  Chart: {len(chart_bytes)//1024}KB")

    # ── Date formatting ────────────────────────────────────────────────────
    try:
        date_obj = datetime.strptime(date, "%Y%m%d")
        date_formatted = date_obj.strftime("%B %d, %Y")
        year = date_obj.year
    except ValueError:
        date_formatted = date
        year = datetime.now().year

    template_vars = {
        "subject": subject,
        "brand": brand,
        "brief": brief,
        "sections": sections,
        "logo_src": logo_src,
        "hero_src": hero_src,
        "hero_fallback": hero_fallback,
        "chart_srcs": chart_srcs,
        "stat_callouts": stat_callouts,
        "date_formatted": date_formatted,
        "year": year,
    }

    # ── Render Jinja2 template ─────────────────────────────────────────────
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(TEMPLATE_FILE.parent)),
        autoescape=jinja2.select_autoescape(["html"]),
    )
    template = env.get_template(TEMPLATE_FILE.name)
    rendered_html = template.render(**template_vars)

    # ── Inline CSS ─────────────────────────────────────────────────────────
    print("  Inlining CSS with premailer...")
    try:
        inlined_html = premailer.transform(
            rendered_html,
            preserve_internal_links=True,
            remove_classes=False,
            strip_important=False,
        )
    except Exception as e:
        print(f"WARNING: premailer failed ({e}). Using un-inlined HTML.", file=sys.stderr)
        inlined_html = rendered_html

    # ── Size check ─────────────────────────────────────────────────────────
    html_bytes_out = inlined_html.encode("utf-8")
    size_kb = len(html_bytes_out) // 1024
    if len(html_bytes_out) > SIZE_WARN_BYTES:
        print(f"WARNING: Newsletter HTML is {size_kb}KB -- over 90KB threshold. Gmail may clip it.")
    else:
        print(f"  HTML size: {size_kb}KB OK")

    # ── Write outputs ──────────────────────────────────────────────────────
    html_out = OUTPUT_DIR / f"newsletter_{date}.html"
    html_out.write_text(inlined_html, encoding="utf-8")
    print(f"  HTML: {html_out}")

    converter = html2text.HTML2Text()
    converter.ignore_links = False
    converter.body_width = 72
    converter.ignore_images = True
    plain_text = f"JMV AUTOMATION NEWSLETTER\n{'='*50}\n\n{subject}\n{date_formatted}\n\n"
    plain_text += converter.handle(rendered_html)
    txt_out = OUTPUT_DIR / f"newsletter_{date}.txt"
    txt_out.write_text(plain_text, encoding="utf-8")
    print(f"  Plain text: {txt_out}")

    brief_out = OUTPUT_DIR / f"brief_{date}.json"
    shutil.copy(BRIEF_FILE, brief_out)
    print(f"  Brief: {brief_out}")

    print(f"\nDone. Open {html_out} in a browser to preview.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Assemble the final newsletter HTML.")
    parser.add_argument("--subject", required=True, help="Chosen email subject line")
    parser.add_argument(
        "--date",
        default=datetime.now().strftime("%Y%m%d"),
        help="Date string YYYYMMDD (default: today)",
    )
    args = parser.parse_args()
    run(args.subject, args.date)
