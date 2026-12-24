import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from hitatlas.tailer import extract_ip, extract_path, is_ignored, is_public_ip


class ExtractIpTest(unittest.TestCase):
    def test_combined_log(self):
        line = '8.8.8.8 - - [10/Oct/2026:13:55:36 +0000] "GET / HTTP/1.1" 200 2326 "-" "curl"'
        self.assertEqual(extract_ip(line), "8.8.8.8")

    def test_ipv6(self):
        self.assertEqual(extract_ip('2001:4860:4860::8888 - - [x] "GET / HTTP/1.1" 200 1'), "2001:4860:4860::8888")

    def test_caddy_json(self):
        self.assertEqual(extract_ip('{"request": {"remote_ip": "1.1.1.1"}}'), "1.1.1.1")
        self.assertEqual(extract_ip('{"request": {"client_ip": "1.0.0.1", "remote_ip": "10.0.0.1"}}'), "1.0.0.1")

    def test_garbage(self):
        self.assertIsNone(extract_ip("not a log line"))
        self.assertIsNone(extract_ip("{broken"))


def log_line(target):
    return f'8.8.8.8 - - [10/Oct/2026:13:55:36 +0000] "GET {target} HTTP/1.1" 200 2326 "-" "curl"'


class IgnorePathTest(unittest.TestCase):
    def test_extracts_path(self):
        self.assertEqual(extract_path(log_line("/health?full=1")), "/health")
        self.assertEqual(extract_path(log_line("http://example.com/health")), "/health")
        self.assertEqual(extract_path(log_line("http://example.com")), "/")
        self.assertEqual(extract_path('{"request": {"uri": "/health?full=1"}}'), "/health")

    def test_garbage_has_no_path(self):
        for line in ("not a log line", "{broken", '{"request": {}}', '8.8.8.8 - - [x] "" 400 0'):
            self.assertIsNone(extract_path(line), line)
            self.assertFalse(is_ignored(line, ["*"]), line)

    def test_exact_path(self):
        self.assertTrue(is_ignored(log_line("/health?full=1"), ["/metrics", "/health"]))
        for target in ("/", "/healthy", "/health/db", "/?next=/health"):
            self.assertFalse(is_ignored(log_line(target), ["/health"]), target)

    def test_wildcard(self):
        self.assertTrue(is_ignored(log_line("/api/internal/ping"), ["/api/internal/*"]))
        self.assertFalse(is_ignored(log_line("/api/public"), ["/api/internal/*"]))

    def test_nothing_ignored_by_default(self):
        self.assertFalse(is_ignored(log_line("/health"), []))


class PublicIpTest(unittest.TestCase):
    def test_filters_non_public(self):
        for ip in ("10.0.0.1", "127.0.0.1", "192.168.1.1", "169.254.1.1", "::1", "224.0.0.1", "nope"):
            self.assertFalse(is_public_ip(ip), ip)

    def test_accepts_public(self):
        self.assertTrue(is_public_ip("8.8.8.8"))
        self.assertTrue(is_public_ip("2001:4860:4860::8888"))


if __name__ == "__main__":
    unittest.main()
