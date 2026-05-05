# Workflow: Generate Newsletter

## Objective
Take a topic string and produce a fully branded JMV Automation HTML newsletter with
infographics, then send it via Gmail. Output: polished HTML file + plain-text fallback + email delivered.

---

## Required Inputs
- **topic**: string — what the newsletter is about (e.g. "AI agents in manufacturing 2025")
- **recipient_email**: string — who receives it
- **tone**: `informative` | `analytical` | `conversational` (default: `informative`)

---

## Pre-flight Checks
Before running any steps, confirm:
1. `.env` has all four keys set: `ANTHROPIC_API_KEY`, `TAVILY_API_KEY`, `KIE_API_KEY`, `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`
2. `brand_config.json` exists in project root
3. `Brand Logo.png` exists in project root
4. `requirements.txt` dependencies are installed (`pip install -r requirements.txt`)

---

## Steps

### Step 1 — Research
```
python tools/research.py --topic "{topic}"
```
- Output: `.tmp/research.json`
- **Check**: file exists and contains at least 5 results with `content` fields
- **Edge case**: if <5 results, re-run with broader topic phrasing

---

### Step 2 — Extract Brief + Subject Lines
```
python tools/extract_brief.py
```
- Output: `.tmp/brief.json`
- **Check**: file contains `data_points` (≥1), `subject_lines` (5), `image_prompt`
- **Action**: print the 5 subject lines to the user and **wait for them to pick one** before proceeding

---

### Step 3 — Write Sections
```
python tools/write_sections.py --tone {tone}
```
- Output: `.tmp/sections.json`
- **Check**: all 5 keys present — `intro`, `core_insight`, `data_spotlight`, `takeaways`, `closing`

---

### Step 4 — Generate Charts
```
python tools/generate_charts.py
```
- Output: `.tmp/charts/chart_*.png` and/or `.tmp/stat_callouts.json`
- **Edge case**: if `data_points` is empty in brief.json, skip this step and log a warning

---

### Step 5 — Generate Hero Image
```
python tools/generate_hero_image.py
```
- Output: `.tmp/hero.png`
- **Edge case**: if kie.ai returns an error, the script sets `hero_fallback: true` in brief.json and continues — the template will render a branded gradient block instead

---

### Step 6 — Assemble Newsletter
```
python tools/assemble_newsletter.py --subject "{chosen subject line}" --date {YYYYMMDD}
```
- Output: `output/newsletter_{YYYYMMDD}.html`, `output/newsletter_{YYYYMMDD}.txt`, `output/brief_{YYYYMMDD}.json`
- **Check**: open `output/newsletter_{YYYYMMDD}.html` in browser to verify visual quality
- **Guard**: script warns if HTML file exceeds 90KB (Gmail clips at ~102KB)

---

### Step 7 — Send via Gmail
```
python tools/send_gmail.py --to "{recipient_email}" --subject "{chosen subject line}" --date {YYYYMMDD}
```
- Sends multipart email (HTML + plain text) via Gmail SMTP
- **Edge case**: if `GMAIL_APP_PASSWORD` is not set, script halts and prints setup instructions

---

### Step 8 — Archive to Google Drive
```
python tools/archive_to_drive.py --date {YYYYMMDD}
```
- Creates (or reuses) the "JMV Automation Newsletters" folder in your Google Drive
- Uploads `newsletter_{YYYYMMDD}.html` and `newsletter_{YYYYMMDD}.txt`
- Appends a record to `output/drive_archive_log.json`
- **First run only**: a browser window opens for Google OAuth sign-in; `token.json` is saved for all future runs
- **Setup required** (one-time): see [Google Drive setup](#google-drive-setup) below

---

## Expected Final Outputs
| File | Purpose |
|------|---------|
| `output/newsletter_{YYYYMMDD}.html` | Full branded HTML newsletter |
| `output/newsletter_{YYYYMMDD}.txt` | Plain-text fallback (spam filter compliance) |
| `output/brief_{YYYYMMDD}.json` | Audit record of research + structure |
| `output/drive_archive_log.json` | Running log of all archived newsletters |
| Email in recipient inbox | Deliverable |
| Google Drive / JMV Automation Newsletters | Permanent archive |

---

## Google Drive Setup (one-time)
1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Create a new project (or select existing)
3. Enable **Google Drive API**
4. Go to **APIs & Services → Credentials → Create Credentials → OAuth 2.0 Client ID**
5. Application type: **Desktop app**
6. Download the JSON file → save as `credentials.json` in the project root
7. Run `python tools/archive_to_drive.py --date {YYYYMMDD}` — a browser will open for sign-in
8. After sign-in, `token.json` is saved and all future runs are automatic

---

## Known Constraints
- **Gmail size limit**: HTML emails over ~102KB get clipped. Keep base64 images small (max 800px wide). If needed, reduce chart count or compress images.
- **kie.ai cost**: ~$0.02/image for Nano Banana standard. One image per newsletter run.
- **Tavily free tier**: 1,000 searches/month. Use `--depth basic` flag if conserving quota.
- **Google Fonts**: rendered in webmail clients (Gmail, Outlook.com) but fall back to Arial/Georgia in desktop apps — this is expected and acceptable.

---

## Self-Improvement Log
Document any recurring issues, rate limits, or workflow improvements here as they're discovered.

| Date | Issue | Fix Applied |
|------|-------|-------------|
| — | — | — |
