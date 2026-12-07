"""Tests for structured diff review and CLI rendering."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from grok_diff.cli import main
from grok_diff.diff_parser import DiffFile
from grok_diff.reviewer import GrokDiffReviewer, render_markdown


class _FakeResponse:
    def __init__(self, status_code: int = 200, payload: dict | None = None) -> None:
        self.status_code = status_code
        self._payload = payload or {}
        self.text = json.dumps(self._payload)

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300

    def json(self) -> dict:
        return self._payload


class ReviewerTests(unittest.TestCase):
    def setUp(self) -> None:
        env = patch.dict(os.environ, {"XAI_API_KEY": "test-key"}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    @patch("grok_diff.reviewer.requests.post")
    def test_reviewer_parses_structured_findings(self, post) -> None:
        post.return_value = _FakeResponse(
            payload={
                "output_text": json.dumps(
                    {
                        "summary": "Found one SQL injection risk.",
                        "findings": [
                            {
                                "severity": "high",
                                "file": "db.py",
                                "line": "12",
                                "issue": "Unsanitized string interpolation in SQL query",
                                "suggestion": "Use parameterized queries.",
                            }
                        ],
                    }
                )
            }
        )

        result = GrokDiffReviewer().review(
            [DiffFile(path="db.py", patch="+cur.execute(f'SELECT {x}')")]
        )
        self.assertTrue(result.has_severity_at_or_above("high"))
        md = render_markdown(result)
        self.assertIn("Found one SQL injection risk.", md)
        self.assertIn("`high`", md)

    @patch("grok_diff.reviewer.requests.post")
    def test_cli_fail_on_returns_exit_code_2(self, post) -> None:
        post.return_value = _FakeResponse(
            payload={
                "output_text": json.dumps(
                    {
                        "summary": "Issue detected",
                        "findings": [
                            {
                                "severity": "high",
                                "file": "a.py",
                                "line": "4",
                                "issue": "Bug",
                                "suggestion": "Fix",
                            }
                        ],
                    }
                )
            }
        )
        with tempfile.TemporaryDirectory() as tmp:
            diff_path = Path(tmp) / "change.diff"
            diff_path.write_text(
                "diff --git a/a.py b/a.py\n+++ b/a.py\n@@ -1 +1 @@\n+x = 1/0\n",
                encoding="utf-8",
            )
            code = main(["--diff-file", str(diff_path), "--fail-on", "high"])
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
