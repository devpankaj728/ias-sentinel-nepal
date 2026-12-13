"""Shared HTTP client factory with consistent headers and redirect handling."""

import httpx

DEFAULT_USER_AGENT = "IAS-Sentinel-Nepal/0.2 (biodiversity-research)"


def create_http_client(timeout: float = 35.0) -> httpx.Client:
    """Create a configured httpx.Client."""
    return httpx.Client(
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": DEFAULT_USER_AGENT},
    )
