import time
from typing import Any, Dict, Iterator, List, Optional
import httpx

from config.settings import get_settings
from src.utils.logging import get_logger

logger = get_logger("ingestion.github_client")


class GitHubAPIError(Exception):
    """Base exception for GitHub API errors."""
    def __init__(self, message: str, status_code: Optional[int] = None, response_text: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_text = response_text


class RateLimitExceededError(GitHubAPIError):
    """Raised when GitHub API rate limit is exhausted."""
    def __init__(self, message: str, reset_timestamp: int):
        super().__init__(message, status_code=403)
        self.reset_timestamp = reset_timestamp


class GitHubClient:
    """Client for GitHub REST API with rate limiting, retries, and pagination."""

    BASE_URL = "https://api.github.com"

    def __init__(
        self,
        token: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 3,
        backoff_factor: float = 1.5,
    ):
        settings = get_settings()
        self.token = token or settings.GITHUB_TOKEN
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor

        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "VeritasOps-Ingestion/1.0",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        self._client = httpx.Client(
            base_url=self.BASE_URL,
            headers=headers,
            timeout=self.timeout,
            follow_redirects=True,
        )

        self.rate_limit_remaining: Optional[int] = None
        self.rate_limit_reset: Optional[int] = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def close(self):
        self._client.close()

    def _update_rate_limit(self, response: httpx.Response):
        remaining = response.headers.get("x-ratelimit-remaining")
        reset_time = response.headers.get("x-ratelimit-reset")
        if remaining is not None:
            self.rate_limit_remaining = int(remaining)
        if reset_time is not None:
            self.rate_limit_reset = int(reset_time)

        if self.rate_limit_remaining is not None and self.rate_limit_remaining < 5:
            logger.warning(
                "GitHub rate limit almost exhausted: %d remaining. Reset at %d",
                self.rate_limit_remaining,
                self.rate_limit_reset or 0,
            )

    def request(self, method: str, endpoint: str, **kwargs) -> httpx.Response:
        """Execute request with retries and rate limit handling."""
        url = endpoint if endpoint.startswith("http") else f"{self.BASE_URL}/{endpoint.lstrip('/')}"
        last_exception = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = self._client.request(method, url, **kwargs)
                self._update_rate_limit(response)

                # Check for rate limiting
                if response.status_code == 403 and "rate limit exceeded" in response.text.lower():
                    reset_time = self.rate_limit_reset or int(time.time() + 60)
                    wait_seconds = max(0, reset_time - int(time.time())) + 2
                    logger.error(
                        "Rate limit exceeded (attempt %d/%d). Reset in %d seconds.",
                        attempt, self.max_retries, wait_seconds
                    )
                    if attempt < self.max_retries:
                        time.sleep(min(wait_seconds, 60))
                        continue
                    raise RateLimitExceededError("GitHub API rate limit exceeded.", reset_timestamp=reset_time)

                # Transient server errors
                if response.status_code in (500, 502, 503, 504):
                    logger.warning(
                        "Transient GitHub server error %d on %s (attempt %d/%d)",
                        response.status_code, url, attempt, self.max_retries
                    )
                    if attempt < self.max_retries:
                        time.sleep(self.backoff_factor ** attempt)
                        continue

                response.raise_for_status()
                return response

            except httpx.HTTPStatusError as e:
                last_exception = GitHubAPIError(
                    f"HTTP error {e.response.status_code} for {url}: {e.response.text}",
                    status_code=e.response.status_code,
                    response_text=e.response.text,
                )
                if e.response.status_code not in (500, 502, 503, 504):
                    raise last_exception from e
            except (httpx.ConnectError, httpx.TimeoutException) as e:
                logger.warning("Network connection/timeout error on %s: %s (attempt %d/%d)", url, str(e), attempt, self.max_retries)
                last_exception = GitHubAPIError(f"Network error accessing {url}: {str(e)}")
                if attempt < self.max_retries:
                    time.sleep(self.backoff_factor ** attempt)
                    continue

        raise last_exception or GitHubAPIError(f"Failed to execute {method} on {url} after {self.max_retries} attempts.")

    def get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Perform GET request and return parsed JSON."""
        response = self.request("GET", endpoint, params=params)
        return response.json()

    def get_paginated(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        max_pages: Optional[int] = None,
        max_items: Optional[int] = None,
        per_page: int = 50,
    ) -> List[Dict[str, Any]]:
        """Paginate through a GitHub API list endpoint up to max_pages or max_items."""
        query_params = dict(params or {})
        query_params["per_page"] = per_page
        current_page = 1
        items: List[Dict[str, Any]] = []

        while True:
            if max_pages and current_page > max_pages:
                logger.info("Reached maximum page limit (%d) for %s", max_pages, endpoint)
                break

            query_params["page"] = current_page
            logger.debug("Fetching page %d for %s (per_page=%d)", current_page, endpoint, per_page)
            data = self.get(endpoint, params=query_params)

            if not isinstance(data, list) or not data:
                break

            for item in data:
                items.append(item)
                if max_items and len(items) >= max_items:
                    logger.info("Reached maximum item limit (%d) for %s", max_items, endpoint)
                    return items

            if len(data) < per_page:
                # Reached last page
                break

            current_page += 1

        return items
