"""Command-line interface for grok-diff."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .diff_parser import parse_unified_diff
from .reviewer import GrokDiffError, GrokDiffReviewer, render_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grok-diff",
        description="Review git diffs using the xAI Grok Responses API.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument(
        "--diff-file",
        default=None,
        help="read unified diff from a file (defaults to git diff or stdin)",
    )
    parser.add_argument(
        "--staged",
        action="store_true",
        help="review staged changes via `git diff --cached`",
    )
    parser.add_argument(
        "--base",
        default=None,
        help="compare against base git ref (e.g., origin/main...HEAD)",
    )
    parser.add_argument("-m", "--model", default=None, help="Grok model ID")
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="output format",
    )
    parser.add_argument(
        "--fail-on",
        choices=("high", "medium", "low"),
        default=None,
        help="exit with code 2 if findings meet or exceed this severity",
    )
    parser.add_argument(
        "--max-chars",
        type=int,
        default=12000,
        help="maximum diff characters per API batch",
    )
    return parser


def _load_diff_text(args: argparse.Namespace) -> str:
    if args.diff_file:
        return Path(args.diff_file).read_text(encoding="utf-8")

    if not sys.stdin.isatty():
        piped = sys.stdin.read()
        if piped.strip():
            return piped

    cmd = ["git", "diff"]
    if args.staged:
        cmd.append("--cached")
    elif args.base:
        cmd.append(args.base)

    try:
        proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
        return proc.stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise GrokDiffError(f"Failed to read git diff: {exc}") from exc


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        raw_diff = _load_diff_text(args)
        files = parse_unified_diff(raw_diff)
        reviewer = GrokDiffReviewer(model=args.model)
        result = reviewer.review(files, max_chars=args.max_chars)
    except GrokDiffError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(render_markdown(result))

    if args.fail_on and result.has_severity_at_or_above(args.fail_on):
        return 2
    return 0
