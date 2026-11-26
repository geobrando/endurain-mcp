"""MCP tools for Endurain activity endpoints."""

from __future__ import annotations

from datetime import date, timedelta

from mcp.server.fastmcp import FastMCP

from endurain_mcp.client import EndurainClient
from endurain_mcp.tools.utils import drop_none, page_result
from endurain_mcp.tools.utils import format_pace as _format_pace
from endurain_mcp.tools.utils import me_id as _me_id

_VALID_SORT_BY = {
    "start_time",
    "distance",
    "duration",
    "pace",
    "elevation",
    "calories",
    "average_hr",
    "name",
    "type",
    "location",
}
_VALID_VISIBILITY = {"public", "followers", "private"}


def _enrich_activity(a: dict) -> dict:
    if a.get("pace") is not None:
        a["pace_formatted"] = _format_pace(a["pace"])
    return a


def _enrich_lap(lap: dict) -> dict:
    for field in ("enhanced_avg_pace", "enhanced_max_pace"):
        if lap.get(field) is not None:
            lap[f"{field}_formatted"] = _format_pace(lap[field])
    return lap


def _list_params(
    activity_type: str | None,
    start_date: str | None,
    end_date: str | None,
    name_contains: str | None,
    sort_by: str | None = None,
    sort_order: str | None = None,
) -> dict:
    if sort_by and sort_by not in _VALID_SORT_BY:
        raise ValueError(
            f"Invalid sort_by '{sort_by}'. Allowed: {', '.join(sorted(_VALID_SORT_BY))}"
        )
    if sort_order and sort_order not in {"asc", "desc"}:
        raise ValueError(f"Invalid sort_order '{sort_order}'. Allowed: 'asc', 'desc'")
    return drop_none(
        type=activity_type,
        start_date=start_date,
        end_date=end_date,
        name_contains=name_contains,
        sort_by=sort_by,
        sort_order=sort_order,
    )


def register(mcp: FastMCP, client: EndurainClient) -> None:
    """Register all activity-related MCP tools."""

    @mcp.tool()
    def list_activities(
        page_number: int = 1,
        num_records: int = 25,
        user_id: str | None = None,
        activity_type: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        name_contains: str | None = None,
        gear_id: str | None = None,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> dict:
        """
        List activities with optional filters and pagination.

        Args:
            page_number: Page index, starting at 1.
            num_records: Records per page (max 200).
            user_id: Another user's UUID; omit for your own activities.
            activity_type: Filter by activity type string: run, trail_run, virtual_run,
                track_run, treadmill_run, ride, gravel_ride, mtb_ride, virtual_ride,
                indoor_ride, commuting_ride, mixed_surface_ride, ebike_ride,
                ebike_mountain_ride, lap_swimming, open_water_swimming, walk,
                indoor_walk, hike, workout, strength_training, cardio_training,
                crossfit, hiit, yoga, rowing, kayaking, stand_up_paddling, surf,
                windsurf, sailing, alpine_ski, nordic_ski, snowboard, snow_shoeing,
                ice_skate, inline_skating, tennis, table_tennis, badminton, squash,
                racquetball, pickleball, padel, soccer, jump_rope, transition.
            start_date: First day to include (YYYY-MM-DD).
            end_date: Last day to include (YYYY-MM-DD).
            name_contains: Substring search on activity name.
            gear_id: Only activities recorded with this gear UUID (own activities only).
            sort_by: One of start_time, distance, duration, pace, elevation, calories,
                average_hr, name, type, location. Default is start_time desc.
            sort_order: "asc" or "desc".

        Returns:
            {"items", "total", "page", "next_page"}. `pace` is raw seconds/metre;
            `pace_formatted` is "mm:ss /km". `next_page` is null on the last page.
        """
        params = _list_params(
            activity_type, start_date, end_date, name_contains, sort_by, sort_order
        )
        params.update(page_number=page_number, num_records=num_records)
        if user_id:
            if gear_id:
                raise ValueError("gear_id can only filter your own activities")
            path = f"/users/{user_id}/activities"
        else:
            path = "/activities"
            if gear_id:
                params["gear_id"] = gear_id
        return page_result(client.get(path, params=params), _enrich_activity)

    @mcp.tool()
    def get_activity(activity_id: str) -> dict:
        """
        Get a single activity by ID.

        Args:
            activity_id: The activity UUID.

        Returns:
            Activity object. `pace` is raw seconds/metre; `pace_formatted` is "mm:ss /km".
        """
        return _enrich_activity(client.get(f"/activities/{activity_id}"))

    @mcp.tool()
    def get_activities_count(
        activity_type: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        name_contains: str | None = None,
    ) -> int:
        """
        Return the number of your activities matching the filters.

        Args:
            activity_type: Optional activity type string, e.g. "run".
            start_date: First day to include (YYYY-MM-DD).
            end_date: Last day to include (YYYY-MM-DD).
            name_contains: Substring search on activity name.

        Returns:
            Integer count.
        """
        params = _list_params(activity_type, start_date, end_date, name_contains)
        params.update(page_number=1, num_records=1)
        return (client.get("/activities", params=params) or {}).get("total", 0)

    def _stats(period: str, user_id: str | None, on_date: str | None) -> dict:
        uid = user_id or _me_id(client)
        params = drop_none(period=period, date=on_date)
        return client.get(f"/users/{uid}/activities/stats", params=params)

    @mcp.tool()
    def get_activities_this_week(user_id: str | None = None, on_date: str | None = None) -> dict:
        """
        Get per-sport totals for the current calendar week.

        Args:
            user_id: User UUID (defaults to you).
            on_date: Your local date (YYYY-MM-DD) to decide which week; defaults to today.

        Returns:
            Dict keyed by sport group (run, bike, swim, walk, hike, rowing, ...,
            other), each {distance (m), time (s), calories}.
        """
        return _stats("week", user_id, on_date)

    @mcp.tool()
    def get_activities_this_month(user_id: str | None = None, on_date: str | None = None) -> dict:
        """
        Get per-sport totals for the current calendar month.

        Not activity counts and not goal progress: use get_distance_stats for counts and
        get_goal_progress for goals.

        Args:
            user_id: User UUID (defaults to you).
            on_date: Your local date (YYYY-MM-DD) to decide which month; defaults to today.

        Returns:
            Dict keyed by sport group, each {distance (m), time (s), calories}.
        """
        return _stats("month", user_id, on_date)

    @mcp.tool()
    def get_activities_week(week_number: int = 0, user_id: str | None = None) -> list[dict]:
        """
        Get the activities of one Monday-to-Sunday week relative to today.

        Args:
            week_number: Weeks ago (0 = current week, 1 = last week, ...).
            user_id: User UUID (defaults to you).

        Returns:
            List of activity objects.
        """
        today = date.today()
        monday = today - timedelta(days=today.weekday(), weeks=week_number)
        params = {
            "start_date": monday.isoformat(),
            "end_date": (monday + timedelta(days=6)).isoformat(),
        }
        path = f"/users/{user_id}/activities" if user_id else "/activities"
        return [_enrich_activity(a) for a in client.iter_pages(path, params)]

    @mcp.tool()
    def get_activity_types() -> dict:
        """
        Return the activity types you have recorded.

        Returns:
            Dict mapping activity type string to its display label.
        """
        return client.get("/activities/types") or {}

    @mcp.tool()
    def edit_activity(
        activity_id: str,
        name: str | None = None,
        description: str | None = None,
        private_notes: str | None = None,
        activity_type: str | None = None,
        visibility: str | None = None,
        gear_id: str | None = None,
        is_hidden: bool | None = None,
    ) -> dict:
        """
        Edit an activity. Only the fields you supply are changed.

        Args:
            activity_id: Activity UUID.
            name: New name.
            description: New description.
            private_notes: Notes only you can see.
            activity_type: New activity type string, e.g. "trail_run".
            visibility: "public", "followers" or "private".
            gear_id: Gear UUID to associate.
            is_hidden: Hide the activity from lists and feeds.

        Returns:
            Updated activity object.
        """
        if visibility is not None and visibility not in _VALID_VISIBILITY:
            raise ValueError(f"visibility must be one of {sorted(_VALID_VISIBILITY)}")
        payload = drop_none(
            name=name,
            description=description,
            private_notes=private_notes,
            activity_type=activity_type,
            visibility=visibility,
            gear_id=gear_id,
            is_hidden=is_hidden,
        )
        if not payload:
            raise ValueError("Supply at least one field to change")
        return _enrich_activity(client.patch_versioned(f"/activities/{activity_id}", payload))

    @mcp.tool()
    def delete_activity(activity_id: str) -> dict:
        """
        Delete an activity permanently.

        Args:
            activity_id: Activity UUID.

        Returns:
            Confirmation.
        """
        client.delete_versioned(f"/activities/{activity_id}")
        return {"deleted": activity_id}

    @mcp.tool()
    def get_activity_streams(activity_id: str) -> list[dict]:
        """
        Get the GPS/sensor streams of an activity.

        Args:
            activity_id: Activity UUID.

        Returns:
            List of stream objects (heart rate, power, cadence, elevation, speed,
            pace, latlng). An empty list also means the activity does not exist.
        """
        return list(client.iter_pages(f"/activities/{activity_id}/streams"))

    @mcp.tool()
    def get_activity_laps(activity_id: str) -> list[dict]:
        """
        Get the laps of an activity.

        Args:
            activity_id: Activity UUID.

        Returns:
            List of laps. `enhanced_avg_pace` / `enhanced_max_pace` are s/m, with
            `*_formatted` ("mm:ss /km") added. Empty also means no such activity.
        """
        return [_enrich_lap(lap) for lap in client.iter_pages(f"/activities/{activity_id}/laps")]

    @mcp.tool()
    def get_distance_stats(
        start_date: str,
        end_date: str | None = None,
        activity_type: str | None = None,
        user_id: str | None = None,
    ) -> dict:
        """
        Aggregate total distance and activity count for a date range.
        Use this for questions like "how many km did I run this year?".

        Distances in the response are kilometers.

        Args:
            start_date: Start of period (YYYY-MM-DD), e.g. "2026-01-01" for year-to-date.
            end_date: End of period (YYYY-MM-DD), defaults to today.
            activity_type: One activity type string, e.g. "run" (see list_activities).
            user_id: User UUID (defaults to you).

        Returns:
            Dict with total_distance_km, total_count and a per_type breakdown.
        """
        end = end_date or date.today().isoformat()
        params = drop_none(start_date=start_date, end_date=end, type=activity_type)
        path = f"/users/{user_id}/activities" if user_id else "/activities"
        activities = list(client.iter_pages(path, params))

        total_meters = sum(a.get("distance") or 0 for a in activities)
        by_type: dict[str, dict] = {}
        for a in activities:
            t = a.get("activity_type") or "unknown"
            entry = by_type.setdefault(t, {"count": 0, "distance_km": 0.0})
            entry["count"] += 1
            entry["distance_km"] = round(entry["distance_km"] + (a.get("distance") or 0) / 1000, 2)

        return {
            "start_date": start_date,
            "end_date": end,
            "total_distance_km": round(total_meters / 1000, 2),
            "total_count": len(activities),
            "per_type": by_type,
        }

    @mcp.tool()
    def refresh_activities(wait_seconds: int = 60) -> dict:
        """
        Sync the last 24 hours from linked integrations (Strava, Garmin Connect).

        The sync runs as a background job; this waits for it up to `wait_seconds`.

        Args:
            wait_seconds: How long to wait for the job (0 returns immediately).

        Returns:
            The job: `status` (queued, running, succeeded, failed), `activity_ids`
            created once it succeeds, and `error_code` if it failed. A job queued with
            `retry_after` is waiting out a provider rate limit and runs again by itself.
        """
        job = client.post("/activities/refresh")
        return client.wait_for_job(job, timeout=wait_seconds)
