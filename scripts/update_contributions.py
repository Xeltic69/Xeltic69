"""Regenerate the open-source contributions section of the profile README.

Counts merged pull requests by USER in repositories owned by someone else
(GitHub search API) and rewrites the block between the CONTRIB markers.
Standard library only; reads the token from GITHUB_TOKEN or GH_TOKEN.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

USER = "Xeltic69"
README = Path(__file__).resolve().parent.parent / "README.md"
START = "<!-- CONTRIB:START -->"
END = "<!-- CONTRIB:END -->"
TOP_ROWS = 12


def search_merged_prs() -> list[str]:
    """Return the owner/name of the repository for every merged PR."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    query = f"author:{USER} type:pr is:merged -user:{USER}"
    repos: list[str] = []
    page = 1
    while True:
        params = urllib.parse.urlencode({"q": query, "per_page": 100, "page": page})
        req = urllib.request.Request(f"https://api.github.com/search/issues?{params}")
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("User-Agent", "profile-readme-updater")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.load(resp)
        items = data.get("items", [])
        repos += [i["repository_url"].split("/repos/", 1)[1] for i in items]
        # The search API returns at most 1000 results.
        if len(items) < 100 or len(repos) >= min(data.get("total_count", 0), 1000):
            return repos
        page += 1
        time.sleep(2)  # stay well inside the search rate limit


def pr_link(repo: str) -> str:
    q = urllib.parse.quote(f"is:pr author:{USER} is:merged")
    return f"[{repo}](https://github.com/{repo}/pulls?q={q})"


def render(repos: list[str]) -> str:
    counts = Counter(repos)
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))
    lines = [
        f"**{len(repos)} merged pull requests** across **{len(counts)} projects** "
        "— mostly bug fixes with regression tests.",
        "",
        "| Project | Merged PRs |",
        "|---|---|",
    ]
    lines += [f"| {pr_link(repo)} | {n} |" for repo, n in ranked[:TOP_ROWS]]
    rest = ranked[TOP_ROWS:]
    if rest:
        lines.append(f"| …and {len(rest)} more projects | {sum(n for _, n in rest)} |")
    all_q = urllib.parse.quote(f"author:{USER} type:pr is:merged -user:{USER}")
    lines += [
        "",
        f"➡️ [All merged pull requests](https://github.com/search?q={all_q}&type=pullrequests)",
    ]
    return "\n".join(lines)


def main() -> int:
    repos = search_merged_prs()
    if not repos:
        print("No merged pull requests found; leaving README unchanged.")
        return 0
    text = README.read_text(encoding="utf-8")
    if START not in text or END not in text:
        print("Markers not found in README.md", file=sys.stderr)
        return 1
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    new = f"{head}{START}\n{render(repos)}\n{END}{tail}"
    if new != text:
        README.write_text(new, encoding="utf-8", newline="\n")
        print("README updated.")
    else:
        print("README already up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
