#!/usr/bin/env python3
import argparse
import json
import sys
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime


def parse_args():
    parser = argparse.ArgumentParser(description="カタログ見張り：GitHubリポジトリの更新を検出")
    parser.add_argument(
        "--targets",
        default=str(Path(__file__).parent / "targets.json"),
        help="監視対象JSONファイルのパス"
    )
    parser.add_argument(
        "--seen",
        default=str(Path(__file__).parent / "seen.json"),
        help="前回見張り状態JSONファイルのパス"
    )
    parser.add_argument(
        "--update-seen",
        action="store_true",
        help="検出後にseenを現在値へ更新"
    )
    return parser.parse_args()


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError:
        return {}


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def fetch_github(repo):
    url = f"https://api.github.com/repos/{repo}"
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "kankotsu-dattai/1.0")
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            return json.load(response)
    except urllib.error.URLError:
        return None


def main():
    args = parse_args()
    targets = load_json(args.targets)
    seen = load_json(args.seen)

    if not isinstance(targets, list):
        print(json.dumps({"changed": [], "unchanged": 0, "skipped_phase1": 0, "error": []}, ensure_ascii=False))
        return

    changed = []
    unchanged = 0
    skipped_phase1 = 0
    errors = []

    for target in targets:
        name = target.get("name", "")
        ttype = target.get("type", "")
        category = target.get("category", "")

        if ttype == "github":
            repo = target.get("repo", "")
            if not repo:
                errors.append({"name": name, "reason": "repo missing"})
                continue

            data = fetch_github(repo)
            if data is None:
                errors.append({"name": name, "repo": repo, "reason": "network error"})
                continue

            pushed_at = data.get("pushed_at")
            if not pushed_at:
                errors.append({"name": name, "repo": repo, "reason": "pushed_at missing"})
                continue

            previous = seen.get(name)
            if previous is None:
                changed.append({
                    "name": name,
                    "repo": repo,
                    "pushed_at": pushed_at,
                    "previous": None
                })
            elif previous != pushed_at:
                changed.append({
                    "name": name,
                    "repo": repo,
                    "pushed_at": pushed_at,
                    "previous": previous
                })
            else:
                unchanged += 1

            if args.update_seen:
                seen[name] = pushed_at

        elif ttype == "saas":
            skipped_phase1 += 1

        else:
            errors.append({"name": name, "reason": f"unknown type: {ttype}"})

    if args.update_seen:
        save_json(args.seen, seen)

    result = {
        "changed": changed,
        "unchanged": unchanged,
        "skipped_phase1": skipped_phase1
    }
    if errors:
        result["error"] = errors

    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()