"""Tests for user and follower tools."""

from __future__ import annotations

import pytest

from ..conftest import params, url


def test_dropped_admin_tools_are_not_registered(server):
    for name in ("create_user", "edit_user", "delete_user", "list_sessions", "delete_session"):
        assert server._tool_manager.get_tool(name) is None


def test_list_users_requires_a_filter(call):
    with pytest.raises(ValueError, match="username"):
        call("list_users")
    with pytest.raises(ValueError, match="3 characters"):
        call("list_users", username_contains="ab")


def test_list_users(call, httpx_mock):
    httpx_mock.add_response(url=url("/users"), json={"items": [{"id": "u2"}], "total": 1})
    assert call("list_users", username_contains="ann")["items"] == [{"id": "u2"}]
    assert params(httpx_mock.get_request())["username_contains"] == "ann"


def test_list_followers_defaults_to_me(call, httpx_mock, me):
    httpx_mock.add_response(url=url("/users/u-me/followers"), json={"items": [], "next": None})
    assert call("list_followers", accepted_only=True) == []
    req = httpx_mock.get_requests(url=url("/users/u-me/followers"))[0]
    assert params(req)["accepted_only"] == "true"


def test_follow_user(call, httpx_mock):
    httpx_mock.add_response(
        method="POST", url=url("/users/u2/followers"), json={"status": "pending"}
    )
    assert call("follow_user", user_id="u2") == {"status": "pending"}


def test_unfollow_user_deletes_my_follow(call, httpx_mock, me):
    httpx_mock.add_response(method="DELETE", url=url("/users/u2/followers/u-me"), status_code=204)
    assert call("unfollow_user", user_id="u2") == {"unfollowed": "u2"}
