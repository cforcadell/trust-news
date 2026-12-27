import httpx


class SearchError(RuntimeError):
    """Base error for shared search infrastructure."""


class SearchConfigurationError(SearchError):
    """The selected provider is unknown or lacks required configuration."""

    retryable = False


class SearchProviderError(SearchError):
    """The upstream provider failed after the configured retry policy."""

    def __init__(
        self,
        provider: str,
        message: str,
        *,
        status_code: int | None = None,
        retry_after: str | None = None,
        error_code: str | None = None,
    ):
        self.provider = provider
        self.status_code = status_code
        self.retry_after = retry_after
        self.error_code = error_code
        super().__init__(message)


class SearchRateLimitTimeout(SearchProviderError):
    """The local rate limiter could not grant a turn within the allowed time."""

    def __init__(self, message: str):
        super().__init__("local-rate-limiter", message, error_code="RATE_LIMIT_WAIT_TIMEOUT")


def provider_http_error_code(status_code: int) -> str:
    if status_code == 429:
        return "PROVIDER_RATE_LIMITED"
    if status_code == 408:
        return "PROVIDER_TIMEOUT"
    if status_code in {401, 403}:
        return "PROVIDER_AUTHENTICATION_FAILED"
    if status_code == 402:
        return "PROVIDER_QUOTA_EXHAUSTED"
    if status_code >= 500:
        return "PROVIDER_UNAVAILABLE"
    return "PROVIDER_HTTP_ERROR"


def provider_transport_error_code(error: httpx.HTTPError) -> str:
    if isinstance(error, httpx.TimeoutException):
        return "PROVIDER_TIMEOUT"
    if isinstance(error, httpx.NetworkError):
        return "PROVIDER_NETWORK_ERROR"
    return "PROVIDER_TRANSPORT_ERROR"
