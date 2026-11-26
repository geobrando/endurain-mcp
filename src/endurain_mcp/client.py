"""Endurain v0.21 API HTTP client, authenticated with an API key."""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Iterator
from typing import Any

import httpx

_log = logging.getLogger(__name__)


API_PREFIX = "/api/v1"
MAX_NUM_RECORDS = 200
JOB_FINAL_STATES = frozenset({"succeeded", "failed"})


class EndurainError(Exception):
    """An error response from Endurain, parsed from its RFC 9457 problem document."""

    def __init__(
        self,
        status: int,
        detail: str,
        type_: str | None = None,
        request_id: str | None = None,
        errors: list | None = None,
        missing_scopes: list | None = None,
    ) -> None:
        self.status = status
        self.detail = detail
        self.type = type_
        self.request_id = request_id
        self.errors = errors
        self.missing_scopes = missing_scopes
        parts = [f"HTTP {status}"]
        if type_ and type_ != "about:blank":
            parts.append(type_.removeprefix("urn:endurain:error:"))
        msg = f"{' '.join(parts)}: {detail}"
        if missing_scopes:
            msg += f" (API key lacks scope: {', '.join(missing_scopes)})"
        if errors:
            msg += f" {errors}"
        if request_id:
            msg += f" [request_id={request_id}]"
        super().__init__(msg)

    @classmethod
    def from_response(cls, response: httpx.Response) -> "EndurainError":
        body: dict = {}
        try:
            parsed = response.json()
            if isinstance(parsed, dict):
                body = parsed
        except ValueError:
            pass
        return cls(
            status=response.status_code,
            detail=str(body.get("detail") or response.reason_phrase or "request failed"),
            type_=body.get("type"),
            request_id=body.get("request_id"),
            errors=body.get("errors"),
            missing_scopes=body.get("missing_scopes"),
        )


class AuthenticationError(EndurainError):
    """The API key was refused (missing, revoked, expired or malformed)."""


class EndurainClient:
    """
    HTTP client for the Endurain v0.21 REST API.

    Authenticates every request with an API key in the `X-API-Key` header, so there
    is no login, token refresh or session to manage. Create the key in Endurain under
    Settings -> Security -> API keys and grant it the scopes the tools need.

    Configuration is read from environment variables:
        ENDURAIN_BASE_URL  - Base URL of the Endurain instance (required)
        ENDURAIN_API_KEY   - API key, `endurain_...` (required)
    """

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        job_timeout: float = 60.0,
    ) -> None:
        self._base_url = (base_url or os.environ.get("ENDURAIN_BASE_URL", "")).rstrip("/")
        api_key = api_key or os.environ.get("ENDURAIN_API_KEY", "")

        if not self._base_url:
            raise ValueError("ENDURAIN_BASE_URL must be set")
        if not api_key:
            raise ValueError("ENDURAIN_API_KEY must be set")

        self.job_timeout = job_timeout
        self._http = httpx.Client(
            base_url=self._base_url,
            timeout=30.0,
            headers={"X-API-Key": api_key, "Accept": "application/json"},
        )

    # ------------------------------------------------------------------
    # Core request
    # ------------------------------------------------------------------

    def request(
        self, method: str, path: str, *, if_match: str | None = None, **kwargs: Any
    ) -> httpx.Response:
        """Send a request and return the raw response, raising EndurainError on 4xx/5xx."""
        headers = dict(kwargs.pop("headers", None) or {})
        if if_match is not None:
            headers["If-Match"] = if_match
        response = self._http.request(method, f"{API_PREFIX}{path}", headers=headers, **kwargs)
        if response.status_code == 401:
            raise AuthenticationError.from_response(response)
        if response.status_code >= 400:
            raise EndurainError.from_response(response)
        return response

    @staticmethod
    def _body(response: httpx.Response) -> Any:
        if response.status_code == 204 or not response.content.strip():
            return None
        try:
            return response.json()
        except ValueError:
            return None

    def get(self, path: str, **kwargs: Any) -> Any:
        return self._body(self.request("GET", path, **kwargs))

    def post(self, path: str, **kwargs: Any) -> Any:
        return self._body(self.request("POST", path, **kwargs))

    def put(self, path: str, **kwargs: Any) -> Any:
        return self._body(self.request("PUT", path, **kwargs))

    def patch(self, path: str, **kwargs: Any) -> Any:
        return self._body(self.request("PATCH", path, **kwargs))

    def delete(self, path: str, **kwargs: Any) -> Any:
        return self._body(self.request("DELETE", path, **kwargs))

    # ------------------------------------------------------------------
    # Optimistic concurrency (ETag / If-Match)
    # ------------------------------------------------------------------

    def get_versioned(self, path: str) -> tuple[Any, str]:
        """GET a record and return (body, etag) for a later If-Match write."""
        response = self.request("GET", path)
        body = self._body(response)
        etag = response.headers.get("ETag")
        if not etag and isinstance(body, dict) and body.get("version") is not None:
            etag = f'"{body["version"]}"'
        if not etag:
            raise EndurainError(response.status_code, f"{path} returned no ETag or version")
        return body, etag

    def write_versioned(
        self, method: str, path: str, *, read_path: str | None = None, **kwargs: Any
    ) -> Any:
        """
        Read the record's current version, then send the write with If-Match.

        A 412 means the record changed between the read and the write; the change is
        re-applied once on top of the fresh version, as the API docs prescribe. `read_path`
        is where the record is read when it differs from the write path.
        """
        for attempt in (1, 2):
            _, etag = self.get_versioned(read_path or path)
            try:
                return self._body(self.request(method, path, if_match=etag, **kwargs))
            except EndurainError as exc:
                if exc.status != 412 or attempt == 2:
                    raise
                _log.debug("412 on %s %s, retrying on the fresh version", method, path)
        raise AssertionError("unreachable")

    def patch_versioned(self, path: str, json: dict, **kwargs: Any) -> Any:
        return self.write_versioned("PATCH", path, json=json, **kwargs)

    def put_versioned(self, path: str, json: dict, **kwargs: Any) -> Any:
        return self.write_versioned("PUT", path, json=json, **kwargs)

    def delete_versioned(self, path: str, **kwargs: Any) -> Any:
        return self.write_versioned("DELETE", path, **kwargs)

    # ------------------------------------------------------------------
    # Pagination
    # ------------------------------------------------------------------

    def iter_pages(
        self, path: str, params: dict | None = None, num_records: int = MAX_NUM_RECORDS
    ) -> Iterator[dict]:
        """Yield every item of a numbered-page list, following `next` until it is null."""
        params = {k: v for k, v in (params or {}).items() if v is not None}
        page: int | None = 1
        while page is not None:
            body = (
                self.get(path, params={**params, "page_number": page, "num_records": num_records})
                or {}
            )
            yield from body.get("items") or []
            page = body.get("next")

    # ------------------------------------------------------------------
    # Background jobs
    # ------------------------------------------------------------------

    def wait_for_job(self, job: dict, timeout: float | None = None) -> dict:
        """
        Poll `GET /jobs/{id}` until the job succeeds or fails, or the timeout passes.

        Returns the last job state read; a job still `queued`/`running` at the timeout
        is returned as-is, and can be read again later with its id.
        """
        timeout = self.job_timeout if timeout is None else timeout
        deadline = time.monotonic() + timeout
        delay = 1.0
        while job.get("status") not in JOB_FINAL_STATES:
            if time.monotonic() + delay > deadline:
                break
            time.sleep(delay)
            response = self.request("GET", f"/jobs/{job['id']}")
            job = self._body(response) or job
            try:
                delay = min(max(float(response.headers.get("Retry-After", 2)), 1.0), 10.0)
            except ValueError:
                delay = 2.0
        return job

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "EndurainClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
