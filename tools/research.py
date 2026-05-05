"""
Step 1: Research
Calls Tavily to gather source material on the topic.
Output: .tmp/research.json
"""

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()

RESULTS_DIR = Path(".tmp")
OUTPUT_FILE = RESULTS_DIR / "research.json"
MIN_RESULTS = 5


def run(topic: str, depth: str = "advanced") -> None:
    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        print("ERROR: TAVILY_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)

    RESULTS_DIR.mkdir(exist_ok=True)

    client = TavilyClient(api_key=api_key)

    print(f"Researching: {topic!r} (depth={depth})")
    response = client.search(topic, search_depth=depth, max_results=10)
    results = response.get("results", [])

    if len(results) < MIN_RESULTS and depth == "advanced":
        print(f"Only {len(results)} results — retrying with basic depth and broader terms...")
        broader = topic.split()[0] if " " in topic else topic
        response = client.search(broader, search_depth="basic", max_results=10)
        results = response.get("results", [])

    if not results:
        print("ERROR: No results returned from Tavily.", file=sys.stderr)
        sys.exit(1)

    output = {
        "topic": topic,
        "result_count": len(results),
        "results": [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": r.get("content", ""),
                "published_date": r.get("published_date", ""),
                "score": r.get("score", 0),
            }
            for r in results
        ],
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"Done. {len(results)} results saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Research a topic via Tavily.")
    parser.add_argument("--topic", required=True, help="Topic to research")
    parser.add_argument("--depth", default="advanced", choices=["basic", "advanced"])
    args = parser.parse_args()
    run(args.topic, args.depth)
