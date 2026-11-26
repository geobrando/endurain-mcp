"""Tests for gear and gear component tools."""

from __future__ import annotations

import pytest

from ..conftest import body, url


def test_create_gear_converts_units(call, httpx_mock):
    httpx_mock.add_response(method="POST", url=url("/gears"), status_code=201, json={"id": "g1"})
    call("create_gear", nickname="Pegasus", gear_type="shoes", initial_km=12.5, purchase_value=130)
    assert body(httpx_mock.get_request()) == {
        "nickname": "Pegasus",
        "gear_type": "shoes",
        "initial_distance": 12500.0,
        "purchase_value": "130.00",
    }


def test_create_gear_rejects_unknown_type(call):
    with pytest.raises(ValueError, match="gear_type"):
        call("create_gear", nickname="x", gear_type="kayak")


def test_edit_gear_resolves_exact_nickname(call, httpx_mock):
    httpx_mock.add_response(
        method="GET",
        url=url("/gears"),
        json={
            "items": [{"id": "g1", "nickname": "Pegasus 41"}, {"id": "g2", "nickname": "Pegasus"}],
            "next": None,
        },
    )
    httpx_mock.add_response(method="GET", url=url("/gears/g2"), json={"version": 4})
    httpx_mock.add_response(method="PATCH", url=url("/gears/g2"), json={"id": "g2"})
    call("edit_gear", current_nickname="pegasus", active=False)
    patch = httpx_mock.get_requests(method="PATCH")[0]
    assert body(patch) == {"active": False}
    assert patch.headers["If-Match"] == '"4"'


def test_edit_gear_unknown_nickname(call, httpx_mock):
    httpx_mock.add_response(url=url("/gears"), json={"items": [], "next": None})
    with pytest.raises(ValueError, match="No gear"):
        call("edit_gear", current_nickname="Ghost", active=False)


def test_delete_gear_returns_server_status(call, httpx_mock):
    httpx_mock.add_response(method="GET", url=url("/gears/g1"), json={"version": 1})
    httpx_mock.add_response(
        method="DELETE", url=url("/gears/g1"), status_code=202, json={"status": "queued"}
    )
    assert call("delete_gear", gear_id="g1") == {"status": "queued"}


def test_create_gear_component(call, httpx_mock):
    httpx_mock.add_response(method="POST", url=url("/gear-components"), json={"id": "c1"})
    call(
        "create_gear_component",
        gear_id="g1",
        type="chain",
        brand="KMC",
        model="X11",
        purchase_value=34.99,
    )
    assert body(httpx_mock.get_request()) == {
        "gear_id": "g1",
        "type": "chain",
        "brand": "KMC",
        "model": "X11",
        "purchase_value": "34.99",
    }
