"""Re-fetch the corpus from the public GitHub API.

The benchmark reads the committed ``bench/corpus/issues.json``; this script is
only here so the corpus can be rebuilt and checked. It needs network access and
an unauthenticated GitHub API budget (60 requests an hour), which is why the
JSON is committed rather than fetched on every run.

    python3 bench/fetch_corpus.py
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

NUMBERS = [116550, 116200, 116946, 118503, 117010, 116377, 118044, 117838,
           116930, 118501, 118259, 114796, 116963, 118495, 118405, 117174]
REPO = "anthropics/claude-code"
OUT = Path(__file__).resolve().parent / "corpus" / "issues.json"


def fetch(number: int) -> dict:
    url = f"https://api.github.com/repos/{REPO}/issues/{number}"
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": "quotagate-corpus"})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    return {
        "number": data["number"],
        "title": data["title"],
        "created_at": data["created_at"],
        "state": data["state"],
        "comments": data["comments"],
        "labels": [label["name"] for label in data["labels"]],
        "author": data["user"]["login"],
        "body": data["body"] or "",
    }


def main() -> int:
    issues = [fetch(number) for number in NUMBERS]
    OUT.write_text(json.dumps(issues, indent=1), encoding="utf-8")
    print(f"wrote {len(issues)} issues to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
