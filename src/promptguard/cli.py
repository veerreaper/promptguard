from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from promptguard.config import ConfigError, load_config
from promptguard.models import RunResult
from promptguard.reports import pull_request_comment, write_html, write_json
from promptguard.runner import run_suite, store_run, write_baseline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="promptguard", description="Run prompt regression tests and create a report.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run", help="Run a YAML prompt test suite.")
    run_parser.add_argument("suite", type=Path, help="Path to a PromptGuard YAML suite.")
    run_parser.add_argument("--baseline", type=Path, help="Baseline JSON file used for regression comparisons.")
    run_parser.add_argument("--save-baseline", type=Path, help="Write this run as a new baseline JSON file.")
    run_parser.add_argument("--json", type=Path, help="Write a machine-readable JSON report.")
    run_parser.add_argument("--html", type=Path, help="Write a self-contained HTML report.")
    run_parser.add_argument("--no-cache", action="store_true", help="Do not cache single-repeat provider responses.")
    run_parser.add_argument("--comment", action="store_true", help="Post or update a GitHub pull request comment.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        suite = load_config(args.suite)
        cache_path = None if args.no_cache else Path(".promptguard/cache.sqlite3")
        run = run_suite(suite, cache_path=cache_path, baseline_path=args.baseline)
        store_run(Path(".promptguard/results.sqlite3"), run)
        if args.json:
            write_json(args.json, run)
        if args.html:
            write_html(args.html, run)
        if args.save_baseline:
            write_baseline(args.save_baseline, run)
        _print_summary(run, args)
        if args.comment:
            post_comment(pull_request_comment(run))
        return 1 if run.failed else 0
    except (ConfigError, ValueError, TypeError, OSError, json.JSONDecodeError) as exc:
        print(f"promptguard: {exc}", file=sys.stderr)
        return 2


def _print_summary(run: RunResult, args: argparse.Namespace) -> None:
    print(f"PromptGuard | {run.name}")
    print(f"Pass rate: {run.pass_rate:.1%} | {len(run.cases)} case/provider combinations")
    print("provider   case                     pass   latency p50/p95    status")
    for case in run.cases:
        latencies = "/".join(f"{value:.1f}" for value in (case.p50_ms, case.p95_ms))
        print(f"{case.provider_id:<10} {case.case_id:<24} {case.pass_rate:>5.0%}   {latencies:<17} {case.classification}")
    if args.html:
        print(f"HTML report: {args.html}")
    if args.json:
        print(f"JSON report: {args.json}")
    if run.failed:
        print("Regression or new failing case detected.", file=sys.stderr)


def post_comment(body: str) -> None:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    repository = os.environ.get("GITHUB_REPOSITORY")
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if not token or not repository or not event_path:
        raise ValueError("--comment needs GITHUB_TOKEN, GITHUB_REPOSITORY, and GITHUB_EVENT_PATH.")
    event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    number = event.get("pull_request", {}).get("number") or event.get("issue", {}).get("number")
    if not isinstance(number, int):
        raise TypeError("The GitHub event does not include a pull request or issue number.")
    base_url = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    endpoint = f"{base_url}/repos/{repository}/issues/{number}/comments"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    try:
        existing = _github_request(Request(f"{endpoint}?per_page=100", headers=headers))
        old = next((comment for comment in existing if "<!-- promptguard-report -->" in comment.get("body", "")), None)
        if old:
            request = Request(f"{base_url}/repos/{repository}/issues/comments/{old['id']}", data=json.dumps({"body": body}).encode(), headers={**headers, "Content-Type": "application/json"}, method="PATCH")
        else:
            request = Request(endpoint, data=json.dumps({"body": body}).encode(), headers={**headers, "Content-Type": "application/json"}, method="POST")
        _github_request(request)
    except (HTTPError, URLError, OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not publish pull request comment ({type(exc).__name__}).") from None


def _github_request(request: Request) -> Any:
    try:
        with urlopen(request, timeout=20) as response:
            payload = response.read()
    except HTTPError as exc:
        raise ValueError(f"GitHub API returned HTTP {exc.code}.") from None
    return json.loads(payload.decode("utf-8"))
