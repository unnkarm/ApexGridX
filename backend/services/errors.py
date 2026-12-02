"""Structured upstream service exception classes."""

from __future__ import annotations


class UpstreamServiceError(RuntimeError):
    """Base error for external API failures."""

    def __init__(self, service: str, detail: str, status_code: int = 502):
        super().__init__(detail)
        self.service = service
        self.detail = detail
        self.status_code = status_code


class UpstreamTimeoutError(UpstreamServiceError):
    def __init__(self, service: str, detail: str = "Upstream request timed out"):
        super().__init__(service, detail, status_code=504)


class UpstreamRateLimitError(UpstreamServiceError):
    def __init__(self, service: str, detail: str = "Upstream rate limit exceeded"):
        super().__init__(service, detail, status_code=503)


class UpstreamUnavailableError(UpstreamServiceError):
    def __init__(self, service: str, detail: str = "Upstream service unavailable"):
        super().__init__(service, detail, status_code=503)
