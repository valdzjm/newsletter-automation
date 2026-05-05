"""
Step 8: Archive Newsletter to Google Drive
Creates (or reuses) a "JMV Automation Newsletters" folder and uploads the HTML file.

One-time setup:
  1. Go to console.cloud.google.com → New Project
  2. Enable "Google Drive API"
  3. Create credentials: OAuth 2.0 Client ID → Desktop app → Download JSON
  4. Save the downloaded file as credentials.json in the project root
  5. Run this script once — a browser window will open for Google sign-in
  6. token.json is saved automatically for all future runs
"""

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

CREDENTIALS_FILE = Path("credentials.json")
TOKEN_FILE = Path("token.json")
DRIVE_FOLDER_NAME = "JMV Automation Newsletters"
SCOPES = ["https://www.googleapis.com/auth/drive.file"]


def get_drive_service():
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError:
        print(
            "ERROR: Google API libraries not installed.\n"
            "Run: pip install google-api-python-client google-auth-oauthlib google-auth-httplib2",
            file=sys.stderr,
        )
        sys.exit(1)

    if not CREDENTIALS_FILE.exists():
        print(
            "ERROR: credentials.json not found.\n"
            "Setup:\n"
            "  1. console.cloud.google.com -> Enable Google Drive API\n"
            "  2. Create OAuth 2.0 Client ID (Desktop app)\n"
            "  3. Download JSON and save as credentials.json in project root",
            file=sys.stderr,
        )
        sys.exit(1)

    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())

    return build("drive", "v3", credentials=creds)


def get_or_create_folder(service, folder_name: str) -> str:
    """Return the Drive folder ID, creating it if it doesn't exist."""
    query = (
        f"name='{folder_name}' and mimeType='application/vnd.google-apps.folder' "
        f"and trashed=false"
    )
    results = service.files().list(q=query, fields="files(id, name)").execute()
    files = results.get("files", [])

    if files:
        folder_id = files[0]["id"]
        print(f"  Found existing folder: {folder_name} (id={folder_id})")
        return folder_id

    # Create new folder
    metadata = {
        "name": folder_name,
        "mimeType": "application/vnd.google-apps.folder",
    }
    folder = service.files().create(body=metadata, fields="id").execute()
    folder_id = folder["id"]
    print(f"  Created folder: {folder_name} (id={folder_id})")
    return folder_id


def upload_file(service, local_path: Path, folder_id: str, mime_type: str) -> dict:
    """Upload a file to Drive folder and return file metadata."""
    from googleapiclient.http import MediaFileUpload

    metadata = {
        "name": local_path.name,
        "parents": [folder_id],
    }
    media = MediaFileUpload(str(local_path), mimetype=mime_type, resumable=False)
    file = service.files().create(
        body=metadata,
        media_body=media,
        fields="id, name, webViewLink",
    ).execute()
    return file


def run(date: str) -> None:
    html_file = Path(f"output/newsletter_{date}.html")
    txt_file = Path(f"output/newsletter_{date}.txt")

    if not html_file.exists():
        print(f"ERROR: {html_file} not found. Run assemble_newsletter.py first.", file=sys.stderr)
        sys.exit(1)

    print("Connecting to Google Drive...")
    service = get_drive_service()

    folder_id = get_or_create_folder(service, DRIVE_FOLDER_NAME)

    print(f"  Uploading {html_file.name}...")
    html_meta = upload_file(service, html_file, folder_id, "text/html")
    print(f"  Uploaded: {html_meta.get('webViewLink', html_meta['id'])}")

    if txt_file.exists():
        print(f"  Uploading {txt_file.name}...")
        txt_meta = upload_file(service, txt_file, folder_id, "text/plain")
        print(f"  Uploaded: {txt_meta.get('webViewLink', txt_meta['id'])}")

    # Save archive record
    record = {
        "date": date,
        "folder": DRIVE_FOLDER_NAME,
        "folder_id": folder_id,
        "files": {
            "html": {
                "name": html_meta["name"],
                "id": html_meta["id"],
                "link": html_meta.get("webViewLink", ""),
            }
        },
    }
    if txt_file.exists():
        record["files"]["txt"] = {
            "name": txt_meta["name"],
            "id": txt_meta["id"],
            "link": txt_meta.get("webViewLink", ""),
        }

    archive_log = Path("output/drive_archive_log.json")
    log = []
    if archive_log.exists():
        log = json.loads(archive_log.read_text())
    log.append(record)
    archive_log.write_text(json.dumps(log, indent=2))

    print(f"\nArchived to Google Drive: '{DRIVE_FOLDER_NAME}'")
    print(f"View folder: https://drive.google.com/drive/folders/{folder_id}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Archive newsletter to Google Drive.")
    parser.add_argument("--date", required=True, help="Date string YYYYMMDD")
    args = parser.parse_args()
    run(args.date)
