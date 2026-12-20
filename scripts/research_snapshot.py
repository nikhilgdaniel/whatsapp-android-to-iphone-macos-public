"""Refresh public GitHub metadata only; never imports or executes upstream code."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOS = {
    "watoi": "residentsummer/watoi",
    "wa-crypt-tools": "ElDavoo/wa-crypt-tools",
    "jalquin-notes": "Jalquin/whatsapp-android-ios-migration-notes",
    "no-reset": "MdShahnawazSheikh/whatsapp-android-to-iphone-no-reset",
    "thegkops": "thegkops/whatsapp-android-to-iphone",
    "inzyz": "Inzyz/whatsapp-android-to-iphone",
    "mobitrix": "MobitrixTechnology/Mobitrix-WhatsAppTrans",
    "wamove": "alicin/wamove",
    "libimobiledevice": "libimobiledevice/libimobiledevice",
    "pymobiledevice3": "doronz88/pymobiledevice3",
    "kwvg-watoi": "kwvg/watoi",
}


def fetch(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": "wamigrate-phase0-audit"})
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            return json.load(response)
    except (urllib.error.URLError, TimeoutError) as exc:
        return {"fetch_error": str(exc)}


def main():
    snapshot = {"retrieved_at": dt.datetime.now(dt.timezone.utc).isoformat(), "repositories": []}
    for name, repo in REPOS.items():
        path = ROOT / "research" / "upstream" / name

        def git(*args):
            return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()

        base = f"https://api.github.com/repos/{repo}"
        meta = fetch(base)
        issues = fetch(base + "/issues?state=all&sort=updated&per_page=20")
        item = {
            "repository": repo, "directory": name, "head": git("rev-parse", "HEAD"),
            "commit_count": int(git("rev-list", "--count", "HEAD")),
            "recent_commits": git("log", "-8", "--format=%H %cI %s").splitlines(),
            "metadata": {key: meta.get(key) for key in (
                "created_at", "pushed_at", "archived", "disabled", "default_branch", "open_issues_count", "license")},
            "metadata_error": meta.get("fetch_error"),
            "issues_sample": [
                {key: issue.get(key) for key in ("number", "title", "state", "html_url", "created_at", "closed_at", "pull_request")}
                for issue in issues
            ] if isinstance(issues, list) else issues,
        }
        snapshot["repositories"].append(item)
        print(repo, item["head"][:12], item["commit_count"], "commits", "metadata:", item["metadata_error"] or "ok")
    output = ROOT / "research" / "evidence" / "repositories.json"
    output.write_text(json.dumps(snapshot, indent=2) + "\n")


if __name__ == "__main__":
    main()
