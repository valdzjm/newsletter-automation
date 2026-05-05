"""
Step 2: Extract Brief
Reads .tmp/research.json, calls Claude to produce a structured brief.
Output: .tmp/brief.json  (topic, key_findings, data_points, subject_lines, image_prompt)
"""

import json
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

RESEARCH_FILE = Path(".tmp/research.json")
OUTPUT_FILE = Path(".tmp/brief.json")
MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """You are a senior editor at JMV Automation, a B2B automation company.
Brand voice: Modern, Smart, Reliable.
Your job is to read research material and extract a structured brief for a newsletter.
Always respond with valid JSON only — no markdown, no explanation outside the JSON."""

USER_PROMPT_TEMPLATE = """Read the following research on "{topic}" and produce a newsletter brief.

RESEARCH:
{research_text}

Return a JSON object with exactly these fields:
{{
  "topic": "<the topic string>",
  "key_findings": ["<finding 1>", "<finding 2>", ...],   // 4-6 most important insights
  "data_points": [
    {{"label": "<short label>", "value": <number>, "unit": "<% or x or $M etc>", "context": "<one sentence>"}}
  ],  // 2-4 concrete stats worth charting. Empty array [] if none found.
  "narrative_angles": ["<angle 1>", "<angle 2>", "<angle 3>"],  // 3 ways to frame the story
  "subject_lines": [
    "<subject line 1>",
    "<subject line 2>",
    "<subject line 3>",
    "<subject line 4>",
    "<subject line 5>"
  ],  // 5 email subject lines — varied styles (question, bold claim, how-to, stat-led, curiosity)
  "image_prompt": "<DALL-E/image generation prompt for a hero illustration — tech/automation theme, NO text in image, editorial style>"
}}"""


def run() -> None:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)

    if not RESEARCH_FILE.exists():
        print(f"ERROR: {RESEARCH_FILE} not found. Run research.py first.", file=sys.stderr)
        sys.exit(1)

    with open(RESEARCH_FILE, encoding="utf-8") as f:
        research = json.load(f)

    topic = research["topic"]
    research_text = "\n\n---\n\n".join(
        f"SOURCE: {r['title']}\nURL: {r['url']}\n{r['content']}"
        for r in research["results"]
    )

    client = anthropic.Anthropic(api_key=api_key)
    print(f"Extracting brief for: {topic!r}...")

    message = client.messages.create(
        model=MODEL,
        max_tokens=2000,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": USER_PROMPT_TEMPLATE.format(
                    topic=topic, research_text=research_text
                ),
            }
        ],
    )

    raw = message.content[0].text.strip()

    # Strip markdown code fences if Claude wrapped the JSON
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        brief = json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"ERROR: Claude returned invalid JSON: {e}", file=sys.stderr)
        print("Raw response:", raw, file=sys.stderr)
        sys.exit(1)

    # Add hero_fallback flag (set to True by generate_hero_image.py on API error)
    brief.setdefault("hero_fallback", False)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(brief, f, indent=2, ensure_ascii=False)

    print(f"\nBrief saved to {OUTPUT_FILE}")
    print("\n" + "=" * 60)
    print("SUBJECT LINE OPTIONS — pick one before continuing:")
    print("=" * 60)
    for i, line in enumerate(brief.get("subject_lines", []), 1):
        print(f"  {i}. {line}")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    run()
