"""Tests for EndurainClient: auth header, errors, concurrency, pages, jobs."""

from __future__ import annotations

import pytest

from endurain_mcp import client as client_mod
from endurain_mcp.client import AuthenticationError, EndurainClient, EndurainError

from .conftest import API_KEY, BASE_URL, params, url


def test_requires_base_url_and_key(monkeypatch):
    monkeypatch.delenv("ENDURAIN_BASE_URL", raising=False)
    monkeypatch.delenv("ENDURAIN_API_KEY", raising=False)
    with pytest.raises(ValueError, match="ENDURAIN_BASE_URL"):
        EndurainClient()
    with pytest.raises(ValueError, match="ENDURAIN_API_KEY"):
        EndurainClient(base_url=BASE_URL)


def test_reads_env(monkeypatch):
    monkeypatch.setenv("ENDURAIN_BASE_URL", BASE_URL + "/")
    monkeypatch.setenv("ENDURAIN_API_KEY", API_KEY)
    with EndurainClient() as c:
        assert c._base_url == BASE_URL


def test_sends_api_key_and_prefix(client, httpx_mock):
    httpx_mock.add_response(url=f"{BASE_URL}/api/v1/profile", json={"id": "u1"})
    assert client.get("/profile") == {"id": "u1"}
    req = httpx_mock.get_request()
    assert req.headers["X-API-Key"] == API_KEY
    assert req.headers["Accept"] == "application/json"
    assert "Authorization" not in req.headers


def test_401_raises_authentication_error(client, httpx_mock):
    httpx_mock.add_response(
        status_code=401,
        json={
            "type": "urn:endurain:error:invalid-api-key",
            "title": "Unauthorized",
            "status": 401,
            "detail": "API key expired",
            "request_id": "r-1",
        },
    )
    with pytest.raises(AuthenticationError) as exc:
        client.get("/profile")
    assert exc.value.status == 401
    assert "invalid-api-key" in str(exc.value)
    assert "request_id=r-1" in str(exc.value)


def test_problem_document_with_missing_scopes(client, httpx_mock):
    httpx_mock.add_response(
        status_code=403,
        json={
            "type": "urn:endurain:error:insufficient-scope",
            "status": 403,
            "detail": "Forbidden",
            "missing_scopes": ["gears:write"],
        },
    )
    with pytest.raises(EndurainError) as exc:
        client.post("/gears", json={})
    assert exc.value.missing_scopes == ["gears:write"]
    assert "API key lacks scope: gears:write" in str(exc.value)


def test_non_json_error_body(client, httpx_mock):
    httpx_mock.add_response(status_code=502, text="Bad Gateway")
    with pytest.raises(EndurainError) as exc:
        client.get("/profile")
    assert exc.value.status == 502


def test_204_returns_none(client, httpx_mock):
    httpx_mock.add_response(method="DELETE", status_code=204)
    assert client.delete("/x") is None


def test_get_versioned_prefers_etag_header(client, httpx_mock):
    httpx_mock.add_response(json={"id": "a", "version": 3}, headers={"ETag": '"7"'})
    assert client.get_versioned("/activities/a") == ({"id": "a", "version": 3}, '"7"')


def test_get_versioned_falls_back_to_version(client, httpx_mock):
    httpx_mock.add_response(json={"id": "a", "version": 3})
    assert client.get_versioned("/activities/a")[1] == '"3"'


def test_get_versioned_without_version_raises(client, httpx_mock):
    httpx_mock.add_response(json={"id": "a"})
    with pytest.raises(EndurainError, match="no ETag"):
        client.get_versioned("/activities/a")


def test_patch_versioned_sends_if_match(client, httpx_mock):
    httpx_mock.add_response(method="GET", json={"id": "a", "version": 2})
    httpx_mock.add_response(method="PATCH", json={"id": "a", "version": 3, "name": "x"})
    assert client.patch_versioned("/activities/a", {"name": "x"})["version"] == 3
    patch = httpx_mock.get_requests(method="PATCH")[0]
    assert patch.headers["If-Match"] == '"2"'


def test_412_retries_once_on_fresh_version(client, httpx_mock):
    httpx_mock.add_response(method="GET", json={"version": 2})
    httpx_mock.add_response(method="PATCH", status_code=412, json={"detail": "stale"})
    httpx_mock.add_response(method="GET", json={"version": 4})
    httpx_mock.add_response(method="PATCH", json={"version": 5})
    assert client.patch_versioned("/gears/g", {"brand": "b"}) == {"version": 5}
    if_match = [r.headers["If-Match"] for r in httpx_mock.get_requests(method="PATCH")]
    assert if_match == ['"2"', '"4"']


def test_412_twice_raises(client, httpx_mock):
    httpx_mock.add_response(method="GET", json={"version": 2}, is_reusable=True)
    httpx_mock.add_response(
        method="DELETE", status_code=412, json={"detail": "stale"}, is_reusable=True
    )
    with pytest.raises(EndurainError) as exc:
        client.delete_versioned("/gears/g")
    assert exc.value.status == 412
    assert len(httpx_mock.get_requests(method="DELETE")) == 2


def test_other_write_errors_are_not_retried(client, httpx_mock):
    httpx_mock.add_response(method="GET", json={"version": 2})
    httpx_mock.add_response(method="PATCH", status_code=422, json={"detail": "bad"})
    with pytest.raises(EndurainError):
        client.patch_versioned("/gears/g", {"brand": "b"})
    assert len(httpx_mock.get_requests(method="PATCH")) == 1


def test_iter_pages_follows_next(client, httpx_mock):
    httpx_mock.add_response(url=url("/gears"), json={"items": [{"id": 1}, {"id": 2}], "next": 2})
    httpx_mock.add_response(url=url("/gears"), json={"items": [{"id": 3}], "next": None})
    ids = [g["id"] for g in client.iter_pages("/gears", {"active": True, "x": None})]
    assert ids == [1, 2, 3]
    p1, p2 = (params(r) for r in httpx_mock.get_requests())
    assert p1 == {"active": "true", "page_number": "1", "num_records": "200"}
    assert p2["page_number"] == "2"


def test_wait_for_job_polls_until_final(client, httpx_mock, monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(client_mod.time, "sleep", sleeps.append)
    httpx_mock.add_response(
        url=url("/jobs/j1"),
        json={"id": "j1", "status": "running"},
        headers={"Retry-After": "30"},
    )
    httpx_mock.add_response(
        url=url("/jobs/j1"), json={"id": "j1", "status": "succeeded", "activity_ids": ["a"]}
    )
    job = client.wait_for_job({"id": "j1", "status": "queued"}, timeout=60)
    assert job["status"] == "succeeded"
    assert sleeps == [1.0, 10.0]  # Retry-After is clamped to 10 s


def test_wait_for_job_zero_timeout_returns_immediately(client, httpx_mock):
    job = {"id": "j1", "status": "queued"}
    assert client.wait_for_job(job, timeout=0) is job
    assert httpx_mock.get_requests() == []
