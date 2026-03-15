"""Tests for github_compare.py"""

import json
import unittest
from unittest.mock import patch, MagicMock
from io import BytesIO
from base64 import b64encode

import github_compare as gc


def _mock_response(data: dict, status: int = 200):
    body = json.dumps(data).encode()
    resp = MagicMock()
    resp.read.return_value = body
    resp.__enter__ = lambda s: s
    resp.__exit__ = MagicMock(return_value=False)
    return resp


class TestGetFileContent(unittest.TestCase):
    def test_decodes_base64_content(self):
        raw = "hello world\n"
        encoded = b64encode(raw.encode()).decode()
        mock_data = {"encoding": "base64", "content": encoded}

        with patch("urllib.request.urlopen", return_value=_mock_response(mock_data)):
            result = gc.get_file_content("owner/repo", "main", "file.txt", None)

        self.assertEqual(result, raw)

    def test_returns_raw_content_when_not_base64(self):
        mock_data = {"content": "raw text"}
        with patch("urllib.request.urlopen", return_value=_mock_response(mock_data)):
            result = gc.get_file_content("owner/repo", "main", "file.txt", None)
        self.assertEqual(result, "raw text")


class TestCompareBranches(unittest.TestCase):
    def test_calls_correct_endpoint(self):
        mock_data = {"status": "ahead", "ahead_by": 2, "behind_by": 0, "files": []}
        captured = {}

        def fake_urlopen(req):
            captured["url"] = req.full_url
            return _mock_response(mock_data)

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            result = gc.compare_branches("owner/repo", "main", "feature", None)

        self.assertIn("/repos/owner/repo/compare/main...feature", captured["url"])
        self.assertEqual(result["status"], "ahead")


class TestPrintCompareSummary(unittest.TestCase):
    def test_summary_no_files(self):
        comparison = {"status": "identical", "ahead_by": 0, "behind_by": 0, "files": []}
        import io, sys
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            gc.print_compare_summary(comparison)
        output = buf.getvalue()
        self.assertIn("No files changed", output)

    def test_summary_with_files(self):
        comparison = {
            "status": "ahead",
            "ahead_by": 1,
            "behind_by": 0,
            "files": [
                {"filename": "README.md", "status": "modified",
                 "additions": 5, "deletions": 2}
            ],
        }
        import io
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            gc.print_compare_summary(comparison)
        output = buf.getvalue()
        self.assertIn("README.md", output)
        self.assertIn("modified", output)


class TestPrintFileDiff(unittest.TestCase):
    def test_shows_diff_when_content_differs(self):
        call_count = [0]
        contents = ["line1\nline2\n", "line1\nline2 changed\n"]

        def fake_get_file_content(repo, ref, path, token):
            idx = call_count[0]
            call_count[0] += 1
            return contents[idx]

        import io
        buf = io.StringIO()
        with patch("github_compare.get_file_content", side_effect=fake_get_file_content), \
             patch("sys.stdout", buf):
            gc.print_file_diff("owner/repo", "main", "feature", "file.txt", None)

        output = buf.getvalue()
        self.assertIn("-line2", output)
        self.assertIn("+line2 changed", output)

    def test_no_diff_when_identical(self):
        content = "same content\n"

        import io
        buf = io.StringIO()
        with patch("github_compare.get_file_content", return_value=content), \
             patch("sys.stdout", buf):
            gc.print_file_diff("owner/repo", "main", "feature", "file.txt", None)

        output = buf.getvalue()
        self.assertIn("No differences found", output)


if __name__ == "__main__":
    unittest.main()
