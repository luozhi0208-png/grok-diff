"""Lightweight AI diff & PR code reviewer powered by xAI Grok."""

from .diff_parser import DiffFile, chunk_diffs, parse_unified_diff
from .reviewer import GrokDiffError, GrokDiffReviewer, ReviewResult, render_markdown

__version__ = "0.1.0"

__all__ = [
    "DiffFile",
    "GrokDiffError",
    "GrokDiffReviewer",
    "ReviewResult",
    "__version__",
    "chunk_diffs",
    "parse_unified_diff",
    "render_markdown",
]
