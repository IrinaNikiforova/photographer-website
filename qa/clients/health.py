"""Health endpoint (OpenAPI tag Operations). Used by the readiness check of a managed service."""

from __future__ import annotations

from clients.api import ApiClient, ApiResult


def get_health(api: ApiClient) -> ApiResult:
    """GET /api/v1/health. No authentication."""
    return api.send("GET", "/api/v1/health")
