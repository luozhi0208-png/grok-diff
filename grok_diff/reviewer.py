"""Structured code review client using xAI Grok /v1/responses."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

import requests

from .diff_parser import DiffFile, chunk_diffs

DEFAULT_BASE_URL = "https://api.x.ai/v1"
DEFAULT_MODEL = "grok-4"

REVIEW_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "severity": {
                        "type": "string",
                        "enum": ["high", "medium", "low"],
                    },
                    "file": {"type": "string"},
                    "line": {"type": "string"},
                    "issue": {"type": "string"},
                    "suggestion": {"type": "string"},
                },
                "required": ["severity", "file", "line", "issue", "suggestion"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["summary", "findings"],
    "additionalProperties": False,
}

SYSTEM_INSTRUCTIONS = (
    "You are a concise senior code reviewer. Focus strictly on real bugs, "
    "security risks, race conditions, broken edge cases, and resource leaks "
    "introduced in the diff. Skip formatting nitpicks."
)


class GrokDiffError(RuntimeError):
    """Raised when diff review fails."""


@dataclass
class ReviewFinding:
    severity: str
    file: str
    line: str
    issue: str
    suggestion: str


@dataclass
class ReviewResult:
    summaries: list[str] = field(default_factory=list)
    findings: list[ReviewFinding] = field(default_factory=list)

    def has_severity_at_or_above(self, threshold: str) -> bool:
        rank = {"low": 1, "medium": 2, "high": 3}
        min_rank = rank[threshold]
        return any(rank.get(f.severity, 0) >= min_rank for f in self.findings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "summaries": self.summaries,
            "findings": [
                {
                    "severity": f.severity,
                    "file": f.file,
                    "line": f.line,
                    "issue": f.issue,
                    "suggestion": f.suggestion,
                }
                for f in self.findings
            ],
        }


class GrokDiffReviewer:
    """Submits diff batches to xAI ``/v1/responses`` with strict JSON schema."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.api_key = api_key or os.environ.get("XAI_API_KEY")
        self.base_url = (
            base_url or os.environ.get("XAI_BASE_URL") or DEFAULT_BASE_URL
        ).rstrip("/")
        self.model = model or os.environ.get("GROK_MODEL") or DEFAULT_MODEL
        self.timeout = timeout

    def review(self, files: list[DiffFile], max_chars: int = 12000) -> ReviewResult:
        """Review parsed diff files and aggregate structured findings."""
        if not files:
            return ReviewResult(summaries=["No diff changes detected."])

        if not self.api_key:
            raise GrokDiffError(
                "XAI_API_KEY is not set. Export it before running grok-diff."
            )

        result = ReviewResult()
        for batch in chunk_diffs(files, max_chars=max_chars):
            payload_text = "\n\n".join(item.patch for item in batch)
            parsed = self._call_responses(payload_text)
            summary = parsed.get("summary")
            if isinstance(summary, str) and summary.strip():
                result.summaries.append(summary.strip())
            for raw_finding in parsed.get("findings", []):
                if not isinstance(raw_finding, dict):
                    continue
                result.findings.append(
                    ReviewFinding(
                        severity=str(raw_finding.get("severity", "low")),
                        file=str(raw_finding.get("file", "unknown")),
                        line=str(raw_finding.get("line", "")),
                        issue=str(raw_finding.get("issue", "")),
                        suggestion=str(raw_finding.get("suggestion", "")),
                    )
                )
        return result

    def _call_responses(self, diff_chunk: str) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "instructions": SYSTEM_INSTRUCTIONS,
            "input": f"Review this unified git diff:\n\n```diff\n{diff_chunk}\n```",
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "diff_review",
                    "strict": True,
                    "schema": REVIEW_SCHEMA,
                }
            },
        }
        try:
            response = requests.post(
                f"{self.base_url}/responses",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise GrokDiffError(f"Could not reach xAI API: {exc}") from exc

        if not response.ok:
            raise GrokDiffError(
                f"xAI API returned HTTP {response.status_code}: {response.text[:300]}"
            )

        try:
            body = response.json()
            text = _extract_text(body)
            parsed = json.loads(text)
        except (ValueError, KeyError, TypeError) as exc:
            raise GrokDiffError(f"Invalid structured review response: {exc}") from exc

        if not isinstance(parsed, dict):
            raise GrokDiffError("Review response JSON was not an object")
        return parsed


def _extract_text(body: dict[str, Any]) -> str:
    if isinstance(body.get("output_text"), str):
        return body["output_text"]
    for item in body.get("output", []):
        if not isinstance(item, dict):
            continue
        for block in item.get("content", []):
            if isinstance(block, dict) and isinstance(block.get("text"), str):
                return block["text"]
    raise KeyError("output_text")


def render_markdown(result: ReviewResult) -> str:
    """Format a :class:`ReviewResult` as Markdown suitable for PR comments."""
    lines: list[str] = ["## Grok Diff Review", ""]
    if result.summaries:
        lines.append("### Summary")
        for summary in result.summaries:
            lines.append(f"- {summary}")
        lines.append("")

    if not result.findings:
        lines.append("No actionable bugs or security issues found.")
        return "\n".join(lines)

    lines.append("### Findings")
    lines.append("| Severity | File | Line | Issue | Suggestion |")
    lines.append("| :--- | :--- | :--- | :--- | :--- |")
    for item in result.findings:
        lines.append(
            f"| `{item.severity}` | `{item.file}` | `{item.line}` | "
            f"{item.issue} | {item.suggestion} |"
        )
    return "\n".join(lines)
