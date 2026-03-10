import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from urllib.parse import urlparse

import requests


class Status(Enum):
    OK = "OK"
    ERROR = "ERROR"
    TIMEOUT = "TIMEOUT"
    INVALID_URL = "INVALID_URL"


@dataclass
class CheckResult:
    url: str
    status: Status
    status_code: Optional[int] = None
    response_time_ms: Optional[float] = None
    error_message: Optional[str] = None
    headers: dict = field(default_factory=dict)


def validate_url(url: str) -> bool:
    """Validate that a URL has a proper scheme and netloc."""
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def check_url(url: str, timeout: float = 10.0, method: str = "GET") -> CheckResult:
    """
    Check a single URL and return the result.
    
    Args:
        url: The URL to check.
        timeout: Request timeout in seconds.
        method: HTTP method (GET, HEAD, POST, etc.).
    
    Returns:
        CheckResult with status, response time, and other details.
    """
    if not validate_url(url):
        return CheckResult(url=url, status=Status.INVALID_URL, error_message="Invalid URL format")

    method = method.upper()
    if method not in ("GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"):
        return CheckResult(url=url, status=Status.ERROR, error_message=f"Unsupported HTTP method: {method}")

    try:
        start = time.monotonic()
        response = requests.request(method, url, timeout=timeout, allow_redirects=True)
        elapsed_ms = (time.monotonic() - start) * 1000

        return CheckResult(
            url=url,
            status=Status.OK,
            status_code=response.status_code,
            response_time_ms=round(elapsed_ms, 2),
            headers=dict(response.headers),
        )
    except requests.exceptions.Timeout:
        return CheckResult(url=url, status=Status.TIMEOUT, error_message="Request timed out")
    except requests.exceptions.ConnectionError as e:
        return CheckResult(url=url, status=Status.ERROR, error_message=f"Connection error: {e}")
    except requests.exceptions.RequestException as e:
        return CheckResult(url=url, status=Status.ERROR, error_message=str(e))


def check_urls(urls: list[str], timeout: float = 10.0, method: str = "GET") -> list[CheckResult]:
    """Check multiple URLs sequentially."""
    return [check_url(url, timeout=timeout, method=method) for url in urls]
