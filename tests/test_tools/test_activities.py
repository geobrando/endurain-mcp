"""Tests for activity tools against a mocked Endurain v0.21 API."""

from __future__ import annotations

import pytest

from ..conftest import body, params, url


def test_list_activities_params_and_enrichment(call, httpx_mock):
    httpx_mock.add_response(
        url=url("/activities"),
        json={
            "items": [{"id": "a1", "pace": 0.3, "activity_type": "run"}],
            "total": 41,
            "page": 1,
            "num_records": 25,
            "next": 2,
        },
    )
    result = call("list_activities", activity_type="trail_run", gear_id="g1", sort_by="distance")
    assert result["items"][0]["pace_formatted"] == "5:00 /km"
    assert (result["total"], result["page"], result["next_page"]) == (41, 1, 2)
    assert params(httpx_mock.get_request()) == {
        "type": "trail_run",
        "gear_id": "g1",
        "sort_by": "distance",
        "page_number": "1",
        "num_records": "25",
    }


def test_list_activities_of_another_user(call, httpx_mock):
    httpx_mock.add_response(url=url("/users/u2/activities"), json={"items": [], "next": None})
    assert call("list_activities", user_id="u2")["items"] == []


def test_list_activities_rejects_gear_filter_for_other_user(call):
    with pytest.raises(ValueError, match="own activities"):
        call("list_activities", user_id="u2", gear_id="g1")


def test_list_activities_rejects_bad_sort(call):
    with pytest.raises(ValueError, match="sort_by"):
        call("list_activities", sort_by="speed")


def test_get_activities_count_uses_total(call, httpx_mock):
    httpx_mock.add_response(url=url("/activities"), json={"items": [{}], "total": 312})
    assert call("get_activities_count", activity_type="run") == 312
    assert params(httpx_mock.get_request())["num_records"] == "1"


def test_this_week_reads_stats_for_me(call, httpx_mock, me):
    httpx_mock.add_response(url=url("/users/u-me/activities/stats"), json={"run": {}})
    assert call("get_activities_this_week", on_date="2026-11-26") == {"run": {}}
    stats = httpx_mock.get_requests(url=url("/users/u-me/activities/stats"))[0]
    assert params(stats) == {"period": "week", "date": "2026-11-26"}


def test_edit_activity_is_versioned(call, httpx_mock):
    httpx_mock.add_response(method="GET", url=url("/activities/a1"), json={"version": 9})
    httpx_mock.add_response(
        method="PATCH", url=url("/activities/a1"), json={"id": "a1", "name": "Long run"}
    )
    assert call("edit_activity", activity_id="a1", name="Long run")["name"] == "Long run"
    patch = httpx_mock.get_requests(method="PATCH")[0]
    assert patch.headers["If-Match"] == '"9"'
    assert body(patch) == {"name": "Long run"}


def test_edit_activity_validates(call):
    with pytest.raises(ValueError, match="at least one"):
        call("edit_activity", activity_id="a1")
    with pytest.raises(ValueError, match="visibility"):
        call("edit_activity", activity_id="a1", visibility="friends")


def test_delete_activity(call, httpx_mock):
    httpx_mock.add_response(method="GET", url=url("/activities/a1"), json={"version": 1})
    httpx_mock.add_response(method="DELETE", url=url("/activities/a1"), status_code=204)
    assert call("delete_activity", activity_id="a1") == {"deleted": "a1"}


def test_get_activity_laps_formats_pace(call, httpx_mock):
    httpx_mock.add_response(
        url=url("/activities/a1/laps"),
        json={"items": [{"enhanced_avg_pace": 0.25}], "next": None},
    )
    assert call("get_activity_laps", activity_id="a1")[0]["enhanced_avg_pace_formatted"] == (
        "4:10 /km"
    )


def test_get_distance_stats_aggregates_all_pages(call, httpx_mock):
    httpx_mock.add_response(
        url=url("/activities"),
        json={
            "items": [
                {"activity_type": "run", "distance": 10000},
                {"activity_type": "ride", "distance": 40500},
            ],
            "next": 2,
        },
    )
    httpx_mock.add_response(
        url=url("/activities"),
        json={"items": [{"activity_type": "run", "distance": 5000}], "next": None},
    )
    stats = call("get_distance_stats", start_date="2026-01-01", end_date="2026-11-26")
    assert stats["total_count"] == 3
    assert stats["total_distance_km"] == 55.5
    assert stats["per_type"]["run"] == {"count": 2, "distance_km": 15.0}


def test_refresh_activities_returns_finished_job(call, httpx_mock):
    httpx_mock.add_response(
        method="POST",
        url=url("/activities/refresh"),
        status_code=202,
        json={"id": "j1", "status": "succeeded", "activity_ids": ["a9"]},
    )
    assert call("refresh_activities")["activity_ids"] == ["a9"]
