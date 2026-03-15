"""
GitHub Content Comparison Tool

Compares content between branches, commits, or files in a GitHub repository
using the GitHub REST API.

Usage:
    python github_compare.py --repo OWNER/REPO --base BASE --head HEAD
    python github_compare.py --repo OWNER/REPO --base main --head feature-branch
    python github_compare.py --repo OWNER/REPO --base abc123 --head def456 --file path/to/file
"""

import argparse
import json
import os
import sys
import urllib.request
import urllib.error
from difflib import unified_diff
from base64 import b64decode


def github_api(path: str, token: str | None = None) -> dict:
    """Fetch data from the GitHub API."""
    url = f"https://api.github.com{path}"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"GitHub API error {e.code}: {body}", file=sys.stderr)
        sys.exit(1)


def get_file_content(repo: str, ref: str, path: str, token: str | None) -> str | None:
    """Fetch and decode a file's content at a given ref."""
    data = github_api(f"/repos/{repo}/contents/{path}?ref={ref}", token)
    if data.get("encoding") == "base64":
        return b64decode(data["content"]).decode(errors="replace")
    return data.get("content")


def compare_branches(repo: str, base: str, head: str, token: str | None) -> dict:
    """Use GitHub's compare API to get changed files between two refs."""
    return github_api(f"/repos/{repo}/compare/{base}...{head}", token)


def print_file_diff(repo: str, base: str, head: str, path: str, token: str | None):
    """Print a unified diff for a single file between two refs."""
    base_content = get_file_content(repo, base, path, token)
    head_content = get_file_content(repo, head, path, token)

    if base_content is None and head_content is None:
        print(f"File '{path}' not found in either ref.")
        return

    base_lines = (base_content or "").splitlines(keepends=True)
    head_lines = (head_content or "").splitlines(keepends=True)

    diff = list(unified_diff(
        base_lines,
        head_lines,
        fromfile=f"{base}:{path}",
        tofile=f"{head}:{path}",
    ))

    if diff:
        print("".join(diff))
    else:
        print(f"No differences found in '{path}'.")


def print_compare_summary(comparison: dict, verbose: bool = False):
    """Print a summary of the comparison result."""
    status = comparison.get("status", "unknown")
    ahead = comparison.get("ahead_by", 0)
    behind = comparison.get("behind_by", 0)
    files = comparison.get("files", [])

    print(f"Status      : {status}")
    print(f"Ahead by    : {ahead} commit(s)")
    print(f"Behind by   : {behind} commit(s)")
    print(f"Files changed: {len(files)}")
    print()

    if not files:
        print("No files changed.")
        return

    # Header
    print(f"{'Status':<10} {'Additions':>10} {'Deletions':>10}  Filename")
    print("-" * 60)
    for f in files:
        print(
            f"{f.get('status', '?'):<10} "
            f"{f.get('additions', 0):>10} "
            f"{f.get('deletions', 0):>10}  "
            f"{f['filename']}"
        )

    if verbose:
        print()
        for f in files:
            patch = f.get("patch")
            if patch:
                print(f"=== {f['filename']} ===")
                print(patch)
                print()


def main():
    parser = argparse.ArgumentParser(description="Compare GitHub content between refs")
    parser.add_argument("--repo", required=True, help="Repository in OWNER/REPO format")
    parser.add_argument("--base", required=True, help="Base branch, tag, or commit SHA")
    parser.add_argument("--head", required=True, help="Head branch, tag, or commit SHA")
    parser.add_argument("--file", help="Compare a specific file path only")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="Show full patch output in summary mode")
    parser.add_argument("--token", help="GitHub personal access token "
                        "(or set GITHUB_TOKEN env var)")
    args = parser.parse_args()

    token = args.token or os.environ.get("GITHUB_TOKEN")

    if args.file:
        print(f"Comparing '{args.file}' between {args.base} and {args.head} in {args.repo}\n")
        print_file_diff(args.repo, args.base, args.head, args.file, token)
    else:
        print(f"Comparing {args.base}...{args.head} in {args.repo}\n")
        comparison = compare_branches(args.repo, args.base, args.head, token)
        print_compare_summary(comparison, verbose=args.verbose)


if __name__ == "__main__":
    main()
