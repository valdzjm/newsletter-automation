"""
Step 5: Generate Hero Image
Calls kie.ai Nano Banana to create a branded hero illustration.
Output: .tmp/hero.png
On API failure: sets hero_fallback=true in brief.json so the template uses a CSS gradient block.

NOTE: Verify the exact kie.ai endpoint at https://docs.kie.ai before first run.
The endpoint below follows their common API pattern. Update if it differs.
"""

import json
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

BRIEF_FILE = Path(".tmp/brief.json")
OUTPUT_FILE = Path(".tmp/hero.png")

# kie.ai API — docs: https://docs.kie.ai/market/google/nanobanana2
KIE_API_BASE = "https://api.kie.ai"
GENERATE_ENDPOINT = f"{KIE_API_BASE}/api/v1/jobs/createTask"
FETCH_ENDPOINT = f"{KIE_API_BASE}/api/v1/jobs/recordInfo"

# Brand style suffix appended to every image prompt
BRAND_STYLE_SUFFIX = (
    ", dark navy #0A2342 and electric cyan #29CCFF color palette, "
    "geometric tech aesthetic, clean editorial illustration style, "
    "no text in image, no watermarks, high quality"
)


def set_fallback(brief: dict) -> None:
    brief["hero_fallback"] = True
    with open(BRIEF_FILE, "w", encoding="utf-8") as f:
        json.dump(brief, f, indent=2, ensure_ascii=False)
    print("  Hero fallback mode set. Template will use branded gradient block.")


def poll_for_image(task_id: str, headers: dict, timeout: int = 180) -> bytes | None:
    """Poll kie.ai for async image generation result."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = requests.get(FETCH_ENDPOINT, headers=headers,
                            params={"taskId": task_id}, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            code = data.get("code", 0)
            task_data = data.get("data", {})
            status = task_data.get("status", task_data.get("state", ""))

            print(f"  Polling... status={status}")

            if status == "success":
                # resultJson is a JSON string containing resultUrls array
                result_json_str = task_data.get("resultJson", "")
                try:
                    result = json.loads(result_json_str)
                    urls = result.get("resultUrls", [])
                    if urls:
                        image_url = urls[0]
                        print(f"  Image ready: {image_url}")
                        img_resp = requests.get(image_url, timeout=60)
                        return img_resp.content
                except (json.JSONDecodeError, TypeError):
                    pass
                print(f"  Task succeeded but could not parse image URL. resultJson: {result_json_str[:200]}", file=sys.stderr)
                return None
            elif status == "fail":
                print(f"  kie.ai task failed: {task_data.get('failMsg')} (code: {task_data.get('failCode')})", file=sys.stderr)
                return None
        else:
            print(f"  Poll error {resp.status_code}: {resp.text[:200]}", file=sys.stderr)
        time.sleep(8)
    print("  Timed out waiting for kie.ai image.", file=sys.stderr)
    return None


def run() -> None:
    api_key = os.environ.get("KIE_API_KEY")
    if not api_key:
        print("WARNING: KIE_API_KEY not set — skipping hero image (fallback mode).")
        with open(BRIEF_FILE, encoding="utf-8") as f:
            brief = json.load(f)
        set_fallback(brief)
        return

    if not BRIEF_FILE.exists():
        print(f"ERROR: {BRIEF_FILE} not found.", file=sys.stderr)
        sys.exit(1)

    with open(BRIEF_FILE, encoding="utf-8") as f:
        brief = json.load(f)

    base_prompt = brief.get("image_prompt", f"Abstract tech illustration for {brief.get('topic', 'automation')}")
    full_prompt = base_prompt + BRAND_STYLE_SUFFIX

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": "nano-banana-2",
        "input": {
            "prompt": full_prompt,
            "aspect_ratio": "16:9",
        },
    }

    print(f"  Requesting hero image from kie.ai...")
    print(f"  Prompt: {full_prompt[:120]}...")

    try:
        resp = requests.post(GENERATE_ENDPOINT, headers=headers, json=payload, timeout=60)
    except requests.RequestException as e:
        print(f"  kie.ai request failed: {e}", file=sys.stderr)
        set_fallback(brief)
        return

    if resp.status_code not in (200, 201, 202):
        print(f"  kie.ai error {resp.status_code}: {resp.text[:300]}", file=sys.stderr)
        set_fallback(brief)
        return

    data = resp.json()

    # kie.ai returns {code, msg, data: {taskId}} — always async
    image_bytes = None
    inner = data.get("data", {})
    task_id = inner.get("taskId") or inner.get("task_id") or data.get("taskId")

    if task_id:
        print(f"  Task created (id={task_id}). Polling for result...")
        image_bytes = poll_for_image(task_id, headers)
    elif "image_url" in data:
        img_resp = requests.get(data["image_url"], timeout=60)
        image_bytes = img_resp.content

    if not image_bytes:
        print("  Could not retrieve image bytes from kie.ai response.", file=sys.stderr)
        set_fallback(brief)
        return

    OUTPUT_FILE.write_bytes(image_bytes)
    print(f"  Hero image saved to {OUTPUT_FILE} ({len(image_bytes) // 1024}KB)")

    # Ensure fallback flag is False
    brief["hero_fallback"] = False
    with open(BRIEF_FILE, "w", encoding="utf-8") as f:
        json.dump(brief, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    run()
