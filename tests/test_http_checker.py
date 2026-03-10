import unittest
from unittest.mock import patch, MagicMock
import time

import requests

from checker.http_checker import validate_url, check_url, check_urls, Status, CheckResult


class TestValidateUrl(unittest.TestCase):
    """Tests for the validate_url helper."""

    def test_valid_http(self):
        self.assertTrue(validate_url("http://example.com"))

    def test_valid_https(self):
        self.assertTrue(validate_url("https://example.com"))

    def test_valid_with_path(self):
        self.assertTrue(validate_url("https://example.com/path?q=1"))

    def test_missing_scheme(self):
        self.assertFalse(validate_url("example.com"))

    def test_ftp_scheme(self):
        self.assertFalse(validate_url("ftp://example.com"))

    def test_empty_string(self):
        self.assertFalse(validate_url(""))

    def test_just_scheme(self):
        self.assertFalse(validate_url("http://"))

    def test_no_netloc(self):
        self.assertFalse(validate_url("http:///path"))


class TestCheckUrl(unittest.TestCase):
    """Tests for the check_url function."""

    @patch("checker.http_checker.requests.request")
    def test_successful_get(self, mock_request):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.headers = {"Content-Type": "text/html"}
        mock_request.return_value = mock_resp

        result = check_url("https://example.com")

        self.assertEqual(result.status, Status.OK)
        self.assertEqual(result.status_code, 200)
        self.assertIsNotNone(result.response_time_ms)
        self.assertIsNone(result.error_message)
        self.assertIn("Content-Type", result.headers)
        mock_request.assert_called_once_with("GET", "https://example.com", timeout=10.0, allow_redirects=True)

    @patch("checker.http_checker.requests.request")
    def test_successful_head(self, mock_request):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.headers = {}
        mock_request.return_value = mock_resp

        result = check_url("https://example.com", method="HEAD")

        mock_request.assert_called_once_with("HEAD", "https://example.com", timeout=10.0, allow_redirects=True)
        self.assertEqual(result.status, Status.OK)

    @patch("checker.http_checker.requests.request")
    def test_server_error(self, mock_request):
        mock_resp = MagicMock()
        mock_resp.status_code = 500
        mock_resp.headers = {}
        mock_request.return_value = mock_resp

        result = check_url("https://example.com")

        self.assertEqual(result.status, Status.OK)  # request succeeded, server returned 500
        self.assertEqual(result.status_code, 500)

    @patch("checker.http_checker.requests.request", side_effect=requests.exceptions.Timeout)
    def test_timeout(self, _mock):
        result = check_url("https://example.com", timeout=1.0)

        self.assertEqual(result.status, Status.TIMEOUT)
        self.assertEqual(result.error_message, "Request timed out")
        self.assertIsNone(result.status_code)

    @patch("checker.http_checker.requests.request", side_effect=requests.exceptions.ConnectionError("refused"))
    def test_connection_error(self, _mock):
        result = check_url("https://example.com")

        self.assertEqual(result.status, Status.ERROR)
        self.assertIn("Connection error", result.error_message)

    @patch("checker.http_checker.requests.request", side_effect=requests.exceptions.RequestException("unknown"))
    def test_generic_request_exception(self, _mock):
        result = check_url("https://example.com")

        self.assertEqual(result.status, Status.ERROR)
        self.assertEqual(result.error_message, "unknown")

    def test_invalid_url(self):
        result = check_url("not-a-url")

        self.assertEqual(result.status, Status.INVALID_URL)
        self.assertIn("Invalid URL", result.error_message)

    def test_unsupported_method(self):
        result = check_url("https://example.com", method="CONNECT")

        self.assertEqual(result.status, Status.ERROR)
        self.assertIn("Unsupported", result.error_message)

    @patch("checker.http_checker.requests.request")
    def test_custom_timeout(self, mock_request):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.headers = {}
        mock_request.return_value = mock_resp

        check_url("https://example.com", timeout=5.0)

        mock_request.assert_called_once_with("GET", "https://example.com", timeout=5.0, allow_redirects=True)

    @patch("checker.http_checker.requests.request")
    def test_response_time_is_positive(self, mock_request):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.headers = {}
        mock_request.return_value = mock_resp

        result = check_url("https://example.com")

        self.assertGreaterEqual(result.response_time_ms, 0)


class TestCheckUrls(unittest.TestCase):
    """Tests for the check_urls batch function."""

    @patch("checker.http_checker.check_url")
    def test_returns_list_of_results(self, mock_check):
        mock_check.return_value = CheckResult(url="https://a.com", status=Status.OK, status_code=200)

        results = check_urls(["https://a.com", "https://b.com"])

        self.assertEqual(len(results), 2)
        self.assertEqual(mock_check.call_count, 2)

    @patch("checker.http_checker.check_url")
    def test_empty_list(self, mock_check):
        results = check_urls([])

        self.assertEqual(results, [])
        mock_check.assert_not_called()

    @patch("checker.http_checker.check_url")
    def test_passes_timeout_and_method(self, mock_check):
        mock_check.return_value = CheckResult(url="https://a.com", status=Status.OK)

        check_urls(["https://a.com"], timeout=3.0, method="POST")

        mock_check.assert_called_once_with("https://a.com", timeout=3.0, method="POST")


class TestCheckResultDataclass(unittest.TestCase):
    """Tests for the CheckResult dataclass defaults."""

    def test_defaults(self):
        r = CheckResult(url="https://x.com", status=Status.OK)
        self.assertIsNone(r.status_code)
        self.assertIsNone(r.response_time_ms)
        self.assertIsNone(r.error_message)
        self.assertEqual(r.headers, {})

    def test_all_fields(self):
        r = CheckResult(
            url="https://x.com",
            status=Status.ERROR,
            status_code=503,
            response_time_ms=123.45,
            error_message="fail",
            headers={"X-Test": "1"},
        )
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.response_time_ms, 123.45)
        self.assertEqual(r.headers["X-Test"], "1")


if __name__ == "__main__":
    unittest.main()
