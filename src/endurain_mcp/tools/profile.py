"""MCP tools for Endurain profile, goals, default gear, notifications and server settings."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from endurain_mcp.client import EndurainClient
from endurain_mcp.tools.utils import drop_none

_INTERVALS = {"daily", "weekly", "monthly", "yearly"}
_GOAL_ACTIVITY_TYPES = {"run", "bike", "swim", "walk", "strength", "cardio"}
_GOAL_TYPES = {
    "calories": "goal_calories",
    "activities": "goal_activities_number",
    "distance": "goal_distance",
    "elevation": "goal_elevation",
    "duration": "goal_duration",
}
_DEFAULT_GEAR_FIELDS = {
    "run_gear_id",
    "trail_run_gear_id",
    "virtual_run_gear_id",
    "ride_gear_id",
    "gravel_ride_gear_id",
    "mtb_ride_gear_id",
    "virtual_ride_gear_id",
    "ows_gear_id",
    "walk_gear_id",
    "hike_gear_id",
    "tennis_gear_id",
    "alpine_ski_gear_id",
    "nordic_ski_gear_id",
    "snowboard_gear_id",
    "windsurf_gear_id",
}


def register(mcp: FastMCP, client: EndurainClient) -> None:
    """Register profile, goal, notification and settings MCP tools."""

    # ------------------------------------------------------------------
    # Goals
    # ------------------------------------------------------------------

    @mcp.tool()
    def list_goals() -> list[dict]:
        """
        List your training goals.

        Returns:
            List of goals: interval, activity_type, goal_type and the goal_* target.
        """
        return list(client.iter_pages("/profile/goals"))

    @mcp.tool()
    def get_goal_progress() -> list[dict]:
        """
        Get progress towards each goal for its current period.

        Each entry has:
          - interval: "daily", "weekly", "monthly" or "yearly"
          - activity_type: "run", "bike", "swim", "walk", "strength" or "cardio"
          - goal_type: "distance", "duration", "elevation", "calories" or "activities"
          - start_date / end_date of the period
          - percentage_completed (0-100)
          - total_* achieved and goal_* target (distance and elevation in meters,
            duration in seconds)

        Returns:
            List of goal progress objects.
        """
        return list(client.iter_pages("/profile/goals/results"))

    @mcp.tool()
    def create_goal(
        interval: str,
        activity_type: str,
        goal_type: str,
        goal_distance: int | None = None,
        goal_duration: int | None = None,
        goal_elevation: int | None = None,
        goal_calories: int | None = None,
        goal_activities_number: int | None = None,
    ) -> dict:
        """
        Create a training goal. Set the goal_* field that matches goal_type.

        Args:
            interval: "daily", "weekly", "monthly" or "yearly".
            activity_type: "run", "bike", "swim", "walk", "strength" or "cardio".
            goal_type: "distance", "duration", "elevation", "calories" or "activities".
            goal_distance: Target distance in meters.
            goal_duration: Target duration in seconds.
            goal_elevation: Target elevation gain in meters.
            goal_calories: Target calories in kcal.
            goal_activities_number: Target number of activities.

        Returns:
            Created goal.
        """
        if interval not in _INTERVALS:
            raise ValueError(f"interval must be one of {sorted(_INTERVALS)}")
        if activity_type not in _GOAL_ACTIVITY_TYPES:
            raise ValueError(f"activity_type must be one of {sorted(_GOAL_ACTIVITY_TYPES)}")
        if goal_type not in _GOAL_TYPES:
            raise ValueError(f"goal_type must be one of {sorted(_GOAL_TYPES)}")
        payload = drop_none(
            interval=interval,
            activity_type=activity_type,
            goal_type=goal_type,
            goal_distance=goal_distance,
            goal_duration=goal_duration,
            goal_elevation=goal_elevation,
            goal_calories=goal_calories,
            goal_activities_number=goal_activities_number,
        )
        if _GOAL_TYPES[goal_type] not in payload:
            raise ValueError(f"goal_type '{goal_type}' needs {_GOAL_TYPES[goal_type]}")
        return client.post("/profile/goals", json=payload)

    @mcp.tool()
    def delete_goal(goal_id: str) -> dict:
        """
        Delete a training goal.

        Args:
            goal_id: Goal UUID.

        Returns:
            Confirmation.
        """
        client.delete_versioned(f"/profile/goals/{goal_id}")
        return {"deleted": goal_id}

    # ------------------------------------------------------------------
    # Default gear
    # ------------------------------------------------------------------

    @mcp.tool()
    def get_default_gear() -> dict:
        """
        Get the gear assigned by default to new activities of each type.

        Returns:
            Dict with one *_gear_id field (gear UUID or null) per activity type:
            run, trail_run, virtual_run, ride, gravel_ride, mtb_ride, virtual_ride,
            ows (open water swim), walk, hike, tennis, alpine_ski, nordic_ski,
            snowboard, windsurf.
        """
        return client.get("/profile/default-gear")

    @mcp.tool()
    def set_default_gear(activity_type_field: str, gear_id: str | None) -> dict:
        """
        Set or clear the default gear for one activity type.

        Args:
            activity_type_field: The field to set, e.g. "run_gear_id" or
                "ride_gear_id" (see get_default_gear for all fields).
            gear_id: Gear UUID, or null to clear the default.

        Returns:
            Updated default gear settings.
        """
        if activity_type_field not in _DEFAULT_GEAR_FIELDS:
            raise ValueError(
                f"activity_type_field must be one of {', '.join(sorted(_DEFAULT_GEAR_FIELDS))}"
            )
        return client.patch_versioned("/profile/default-gear", {activity_type_field: gear_id})

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------

    @mcp.tool()
    def list_notifications(
        num_records: int = 25, unread_only: bool = False, cursor: str | None = None
    ) -> dict:
        """
        List your notifications, newest first.

        Args:
            num_records: Records per page (max 200).
            unread_only: Only unread notifications.
            cursor: `next_cursor` from a previous call, to read the next page.

        Returns:
            {"items", "next_cursor"}; next_cursor is null on the last page.
        """
        params = drop_none(num_records=num_records, unread_only=unread_only, cursor=cursor)
        body = client.get("/notifications", params=params) or {}
        return {"items": body.get("items") or [], "next_cursor": body.get("next_cursor")}

    @mcp.tool()
    def mark_notification_read(notification_id: str) -> dict:
        """
        Mark one notification as read.

        Args:
            notification_id: Notification UUID.

        Returns:
            Confirmation.
        """
        client.post(f"/notifications/{notification_id}/read")
        return {"read": notification_id}

    # ------------------------------------------------------------------
    # Server settings
    # ------------------------------------------------------------------

    @mcp.tool()
    def get_server_settings() -> dict:
        """
        Get the server's public settings (units, currency, sign-up and SSO options).

        Returns:
            Public server settings.
        """
        return client.get("/public/server-settings")
