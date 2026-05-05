"""
Step 7: Send via Gmail
Reads the assembled HTML, extracts all base64-embedded images, attaches them as
inline CID MIME parts, and sends via Gmail SMTP with App Password.

Gmail blocks data: URI images — CID attachments are the correct email standard.
The HTML file on disk (for browser preview / Drive archive) keeps data URIs.
Only the sent email uses CID references.

Setup:
  1. Enable 2-Step Verification on your Google Account
  2. Go to myaccount.google.com/apppasswords
  3. Create an app password for "Mail" and paste it as GMAIL_APP_PASSWORD in .env
"""

import argparse
import base64
import os
import re
import smtplib
import sys
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587


def extract_and_replace_images(html: str) -> tuple[str, list[tuple[str, bytes, str]]]:
    """
    Find all data URI images in the HTML, replace with cid: references,
    and return the modified HTML plus a list of (cid, bytes, mime_type) tuples.
    """
    images = []

    def replacer(match):
        mime_type = match.group(1)   # e.g. "image/jpeg"
        b64_data  = match.group(2)   # base64 string
        img_bytes = base64.b64decode(b64_data)
        cid = f"img{len(images)}@jmvautomation.com"
        images.append((cid, img_bytes, mime_type))
        return f'src="cid:{cid}"'

    # Match src="data:image/TYPE;base64,DATA"
    pattern = r'src="data:(image/[^;]+);base64,([A-Za-z0-9+/=\s]+?)"'
    new_html = re.sub(pattern, replacer, html)
    return new_html, images


def run(to: str, subject: str, date: str) -> None:
    gmail_address = os.environ.get("GMAIL_ADDRESS", "").strip()
    app_password  = os.environ.get("GMAIL_APP_PASSWORD", "").strip()

    if not gmail_address or not app_password:
        print(
            "ERROR: GMAIL_ADDRESS and GMAIL_APP_PASSWORD must be set in .env.\n"
            "Setup: myaccount.google.com -> Security -> 2-Step Verification -> App Passwords",
            file=sys.stderr,
        )
        sys.exit(1)

    html_file = Path(f"output/newsletter_{date}.html")
    txt_file  = Path(f"output/newsletter_{date}.txt")

    if not html_file.exists():
        print(f"ERROR: {html_file} not found. Run assemble_newsletter.py first.", file=sys.stderr)
        sys.exit(1)

    html_content  = html_file.read_text(encoding="utf-8")
    plain_content = txt_file.read_text(encoding="utf-8") if txt_file.exists() else ""

    # Extract images and replace data URIs with cid: references
    html_for_email, inline_images = extract_and_replace_images(html_content)
    print(f"  Found {len(inline_images)} inline image(s) to attach as CID parts")

    # ── Build MIME structure ────────────────────────────────────────────────
    # multipart/mixed
    #   multipart/alternative
    #     text/plain
    #     multipart/related
    #       text/html  (with cid: references)
    #       image/*    (inline attachment per image)

    msg_related = MIMEMultipart("related")
    msg_related.attach(MIMEText(html_for_email, "html", "utf-8"))

    for cid, img_bytes, mime_type in inline_images:
        subtype = mime_type.split("/")[1]  # "jpeg" or "png"
        img_part = MIMEImage(img_bytes, _subtype=subtype)
        img_part.add_header("Content-ID", f"<{cid}>")
        img_part.add_header("Content-Disposition", "inline")
        msg_related.attach(img_part)

    msg_alt = MIMEMultipart("alternative")
    if plain_content:
        msg_alt.attach(MIMEText(plain_content, "plain", "utf-8"))
    msg_alt.attach(msg_related)

    msg = MIMEMultipart("mixed")
    msg["Subject"] = subject
    msg["From"]    = f"JMV Automation <{gmail_address}>"
    msg["To"]      = to
    msg.attach(msg_alt)

    # ── Send ───────────────────────────────────────────────────────────────
    print(f"Connecting to Gmail SMTP ({SMTP_HOST}:{SMTP_PORT})...")
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(gmail_address, app_password)
            server.sendmail(gmail_address, [to], msg.as_bytes())
    except smtplib.SMTPAuthenticationError:
        print(
            "ERROR: Gmail authentication failed.\n"
            "Check that GMAIL_APP_PASSWORD is a valid 16-character App Password.",
            file=sys.stderr,
        )
        sys.exit(1)
    except smtplib.SMTPException as e:
        print(f"ERROR: SMTP error -- {e}", file=sys.stderr)
        sys.exit(1)

    print(f"Email sent to {to}")
    print(f"Subject: {subject}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Send newsletter via Gmail SMTP.")
    parser.add_argument("--to",      required=True, help="Recipient email address")
    parser.add_argument("--subject", required=True, help="Email subject line")
    parser.add_argument("--date",    required=True, help="Date string YYYYMMDD matching output files")
    args = parser.parse_args()
    run(args.to, args.subject, args.date)
