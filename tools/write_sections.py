"""
Step 3: Write Sections
Makes 5 Claude calls (one per section) using the brief and brand voice.
Output: .tmp/sections.json
"""

import argparse
import json
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

BRIEF_FILE = Path(".tmp/brief.json")
OUTPUT_FILE = Path(".tmp/sections.json")
MODEL = "claude-sonnet-4-6"

BRAND_SYSTEM = """You are a senior copywriter for JMV Automation.
Brand: {brand_name} — {tagline}
Voice: Modern, Smart, Reliable. Direct, confident, insight-driven. No filler. No hype.
Write for B2B professionals who value clarity and actionable intelligence.
Topic: {topic}"""

SECTION_CONFIGS = {
    "intro": {
        "instruction": """Write the newsletter INTRO (80 words max).
- Lead with a hook that establishes stakes or a surprising angle
- Do not introduce yourself or the company
- End with a sentence that makes the reader want to continue
- No subheadings. Plain prose only.
Return ONLY the paragraph text.""",
    },
    "core_insight": {
        "instruction": """Write the CORE INSIGHT section (300-380 words).
- This is the main narrative. Go deep on the most important angle.
- Reference 2-3 specific data points or facts from the research brief provided.
- Structure: context → complication → insight → implication
- Use short paragraphs (2-4 sentences each). Separate with a blank line.
- No bullet points. Prose only.
Return ONLY the section text (multiple paragraphs, separated by blank lines).""",
    },
    "data_spotlight": {
        "instruction": """Write the DATA SPOTLIGHT intro (1-2 sentences per data point below).
For each data point, write one sentence that bridges the number to its real-world implication.
Keep each sentence punchy and specific. No fluff.
Return ONLY the bridge sentences as plain text (no bullets, no labels).""",
    },
    "takeaways": {
        "instruction": """Write 4-5 KEY TAKEAWAYS as a JSON array of strings.
Each takeaway should be:
- 1 sentence, action-oriented or insight-oriented
- Start with a strong verb or specific noun
- Specific enough to be useful, brief enough to scan
Example format: ["Audit your current automation stack for...", "Prioritize vendors that offer..."]
Return ONLY a valid JSON array of strings.""",
    },
    "closing": {
        "instruction": """Write the CLOSING paragraph (50-70 words).
- Synthesize the key message in one sentence
- Add a forward-looking statement about what this means for the reader
- End with a CTA line that feels natural, not salesy (e.g. "Reply to this email...", "Book a call...")
- Signed off as: The JMV Automation Team
Return ONLY the closing text.""",
    },
}


def call_claude(client: anthropic.Anthropic, system: str, user: str) -> str:
    message = client.messages.create(
        model=MODEL,
        max_tokens=1500,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return message.content[0].text.strip()


def run(tone: str = "informative") -> None:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)

    if not BRIEF_FILE.exists():
        print(f"ERROR: {BRIEF_FILE} not found. Run extract_brief.py first.", file=sys.stderr)
        sys.exit(1)

    with open(BRIEF_FILE, encoding="utf-8") as f:
        brief = json.load(f)

    client = anthropic.Anthropic(api_key=api_key)

    topic = brief["topic"]
    key_findings = "\n".join(f"- {f}" for f in brief.get("key_findings", []))
    data_points_text = "\n".join(
        f"- {dp['label']}: {dp['value']}{dp['unit']} — {dp['context']}"
        for dp in brief.get("data_points", [])
    )
    research_context = f"Key findings:\n{key_findings}\n\nData points:\n{data_points_text}"

    tone_note = {
        "informative": "Tone: clear, authoritative, educational.",
        "analytical": "Tone: data-driven, precise, thought-leadership.",
        "conversational": "Tone: friendly, direct, accessible — like a smart colleague.",
    }.get(tone, "Tone: clear and professional.")

    with open("brand_config.json", encoding="utf-8") as f:
        brand = json.load(f)

    system_prompt = BRAND_SYSTEM.format(
        brand_name=brand["brand_name"],
        tagline=brand["tagline"],
        topic=topic,
    ) + f"\n{tone_note}"

    sections = {}
    for section_name, config in SECTION_CONFIGS.items():
        print(f"  Writing {section_name}...")
        user_prompt = f"{research_context}\n\n{config['instruction']}"
        raw = call_claude(client, system_prompt, user_prompt)

        if section_name == "takeaways":
            # Claude returns JSON array; parse and validate
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()
            try:
                bullets = json.loads(raw)
                if not isinstance(bullets, list):
                    raise ValueError("Expected a list")
                sections["takeaways"] = bullets
            except (json.JSONDecodeError, ValueError):
                # Fallback: split by newlines and clean up
                lines = [l.strip().lstrip("-•▶").strip() for l in raw.splitlines() if l.strip()]
                sections["takeaways"] = lines[:5]
        else:
            sections[section_name] = raw

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(sections, f, indent=2, ensure_ascii=False)

    print(f"\nAll sections written to {OUTPUT_FILE}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Write newsletter sections via Claude.")
    parser.add_argument(
        "--tone",
        default="informative",
        choices=["informative", "analytical", "conversational"],
    )
    args = parser.parse_args()
    run(args.tone)
