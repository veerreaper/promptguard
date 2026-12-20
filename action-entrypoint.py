from __future__ import annotations

import os

from promptguard.cli import main


def run() -> int:
    suite = os.environ.get("INPUT_SUITE", "promptguard.yml")
    html_path = os.environ.get("INPUT_HTML_REPORT", ".promptguard/report.html")
    json_path = os.environ.get("INPUT_JSON_REPORT", ".promptguard/report.json")
    arguments = ["run", suite, "--html", html_path, "--json", json_path]
    baseline = os.environ.get("INPUT_BASELINE", "")
    if baseline:
        arguments.extend(["--baseline", baseline])
    if os.environ.get("INPUT_NO_CACHE", "false").lower() == "true":
        arguments.append("--no-cache")
    token = os.environ.get("INPUT_GITHUB_TOKEN", "")
    if token:
        os.environ["GITHUB_TOKEN"] = token
    if os.environ.get("INPUT_POST_COMMENT", "false").lower() == "true":
        arguments.append("--comment")
    return main(arguments)


if __name__ == "__main__":
    raise SystemExit(run())
