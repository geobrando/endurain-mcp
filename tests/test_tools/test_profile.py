"""Tests for goals, default gear, notifications and server settings."""

from __future__ import annotations

import pytest

from ..conftest import body, params, url


def test_create_goal_validates(call):
    with pytest.raises(ValueError, match="interval"):
        call("create_goal", interval="hourly", activity_type="run", goal_type="distance")
    with pytest.raises(ValueError, match="goal_distance"):
        call("create_goal", interval="weekly", activity_type="run", goal_type="distance")


def test_create_goal(call, httpx_mock):
    httpx_mock.add_response(method="POST", url=url("/profile/goals"), json={"id": "go1"})
    call(
        "create_goal",
        interval="weekly",
        activity_type="run",
        goal_type="distance",
        goal_distance=40000,
    )
    assert body(httpx_mock.get_request()) == {
        "interval": "weekly",
        "activity_type": "run",
        "goal_type": "distance",
        "goal_distance": 40000,
    }


def test_set_default_gear_can_clear(call, httpx_mock):
    httpx_mock.add_response(method="GET", url=url("/profile/default-gear"), json={"version": 5})
    httpx_mock.add_response(method="PATCH", url=url("/profile/default-gear"), json={})
    call("set_default_gear", activity_type_field="run_gear_id", gear_id=None)
    patch = httpx_mock.get_requests(method="PATCH")[0]
    assert body(patch) == {"run_gear_id": None}
    assert patch.headers["If-Match"] == '"5"'


def test_set_default_gear_rejects_unknown_field(call):
    with pytest.raises(ValueError, match="activity_type_field"):
        call("set_default_gear", activity_type_field="swim_gear_id", gear_id="g1")


def test_list_notifications_cursor(call, httpx_mock):
    httpx_mock.add_response(
        url=url("/notifications"), json={"items": [{"id": "n1"}], "next_cursor": "abc"}
    )
    result = call("list_notifications", unread_only=True, cursor="xyz")
    assert result == {"items": [{"id": "n1"}], "next_cursor": "abc"}
    assert params(httpx_mock.get_request()) == {
        "num_records": "25",
        "unread_only": "true",
        "cursor": "xyz",
    }


def test_mark_notification_read(call, httpx_mock):
    httpx_mock.add_response(method="POST", url=url("/notifications/n1/read"), status_code=204)
    assert call("mark_notification_read", notification_id="n1") == {"read": "n1"}
