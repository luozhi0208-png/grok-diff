"""Tests for unified diff parsing and chunking."""

from __future__ import annotations

import unittest

from grok_diff.diff_parser import chunk_diffs, parse_unified_diff

SAMPLE_DIFF = """diff --git a/app.py b/app.py
index 1111111..2222222 100644
--- a/app.py
+++ b/app.py
@@ -1,3 +1,4 @@
 def add(a, b):
+    print("debug")
     return a + b
diff --git a/util.py b/util.py
index 3333333..4444444 100644
--- a/util.py
+++ b/util.py
@@ -1 +1 @@
-x = 1
+x = 2
"""


class DiffParserTests(unittest.TestCase):
    def test_parse_unified_diff_splits_files_and_counts(self) -> None:
        files = parse_unified_diff(SAMPLE_DIFF)
        self.assertEqual(len(files), 2)
        self.assertEqual(files[0].path, "app.py")
        self.assertEqual(files[0].additions, 1)
        self.assertEqual(files[0].deletions, 0)
        self.assertEqual(files[1].path, "util.py")
        self.assertEqual(files[1].additions, 1)
        self.assertEqual(files[1].deletions, 1)

    def test_chunk_diffs_batches_by_max_chars(self) -> None:
        files = parse_unified_diff(SAMPLE_DIFF)
        batches = chunk_diffs(files, max_chars=200)
        self.assertEqual(len(batches), 2)

    def test_empty_diff_returns_empty_list(self) -> None:
        self.assertEqual(parse_unified_diff("   \n"), [])


if __name__ == "__main__":
    unittest.main()
