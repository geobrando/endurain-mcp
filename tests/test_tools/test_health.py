"""Tests for health tools (sleep, weight, steps, targets)."""

from __future__ import annotations

import pytest

from ..conftest import body, params, url


def test_list_weight_filters(call, httpx_mock):
    httpx_mock.add_response(url=url("/health/weight"), json={"items": [], "total": 0})
    call("list_weight", start_date="2026-11-01", end_date="2026-11-26")
    assert params(httpx_mock.get_request()) == {
        "page_number": "1",
        "num_records": "25",
        "start_date": "2026-11-01",
        "end_date": "2026-11-26",
    }


def test_create_weight_uses_api_field_names(call, httpx_mock):
    httpx_mock.add_response(method="POST", url=url("/health/weight"), json={"id": "w1"})
    call("create_weight", date="2026-11-26", weight_kg=78.4, body_fat_percent=18.2)
    assert body(httpx_mock.get_request()) == {
        "date": "2026-11-26",
        "weight_kg": 78.4,
        "body_fat_percent": 18.2,
    }


def test_create_sleep_validates_hrv(call):
    with pytest.raises(ValueError, match="hrv_status"):
        call("create_sleep", date="2026-11-26", total_sleep_seconds=27000, hrv_status="GOOD")


def test_edit_steps_is_versioned(call, httpx_mock):
    httpx_mock.add_response(method="GET", url=url("/health/steps/s1"), json={"version": 1})
    httpx_mock.add_response(method="PATCH", url=url("/health/steps/s1"), json={"steps": 9000})
    assert call("edit_steps", steps_id="s1", steps=9000) == {"steps": 9000}
    assert httpx_mock.get_requests(method="PATCH")[0].headers["If-Match"] == '"1"'


def test_edit_steps_needs_a_field(call):
    with pytest.raises(ValueError, match="at least one"):
        call("edit_steps", steps_id="s1")


def test_delete_sleep(call, httpx_mock):
    httpx_mock.add_response(method="GET", url=url("/health/sleep/s1"), json={"version": 3})
    httpx_mock.add_response(method="DELETE", url=url("/health/sleep/s1"), status_code=204)
    assert call("delete_sleep", sleep_id="s1") == {"deleted": "s1"}


def test_edit_health_targets(call, httpx_mock):
    httpx_mock.add_response(method="GET", url=url("/health/targets"), json={"version": 2})
    httpx_mock.add_response(method="PATCH", url=url("/health/targets"), json={"steps": 12000})
    call("edit_health_targets", steps=12000)
    assert body(httpx_mock.get_requests(method="PATCH")[0]) == {"steps": 12000}
