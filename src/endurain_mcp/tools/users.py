"""MCP tools for Endurain user and follower endpoints.

User administration (create/edit/delete users) and session management need scopes an
API key can never hold (`users:write`, `account:security`), so they are not exposed.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from endurain_mcp.client import EndurainClient
from endurain_mcp.tools.utils import drop_none, page_result
from endurain_mcp.tools.utils import me_id as _me_id


def register(mcp: FastMCP, client: EndurainClient) -> None:
    """Register user and follower MCP tools."""

    @mcp.tool()
    def get_me() -> dict:
        """
        Get your own profile.

        Returns:
            Your user object, including its UUID `id`.
        """
        return client.get("/profile")

    @mcp.tool()
    def list_users(
        username_contains: str | None = None,
        username: str | None = None,
        page_number: int = 1,
        num_records: int = 25,
    ) -> dict:
        """
        Search users by username.

        One of the two filters is required: an API key cannot list every user.

        Args:
            username_contains: Substring of the username, at least 3 characters.
            username: Exact username.
            page_number: Page index starting at 1.
            num_records: Records per page (max 100).

        Returns:
            {"items", "total", "page", "next_page"}.
        """
        if not username and not username_contains:
            raise ValueError("Provide username or username_contains (3+ characters)")
        if username_contains is not None and len(username_contains) < 3:
            raise ValueError("username_contains needs at least 3 characters")
        params = drop_none(
            username=username,
            username_contains=username_contains,
            page_number=page_number,
            num_records=num_records,
        )
        return page_result(client.get("/users", params=params))

    @mcp.tool()
    def get_user(user_id: str) -> dict:
        """
        Get a user's public profile.

        Args:
            user_id: User UUID.

        Returns:
            User object.
        """
        return client.get(f"/users/{user_id}")

    @mcp.tool()
    def list_followers(user_id: str | None = None, accepted_only: bool = False) -> list[dict]:
        """
        List the users who follow a user.

        Args:
            user_id: User UUID (defaults to you).
            accepted_only: Leave out follow requests still pending.

        Returns:
            List of follow relationships with their status.
        """
        uid = user_id or _me_id(client)
        return list(client.iter_pages(f"/users/{uid}/followers", {"accepted_only": accepted_only}))

    @mcp.tool()
    def list_following(user_id: str | None = None, accepted_only: bool = False) -> list[dict]:
        """
        List the users a user follows.

        Args:
            user_id: User UUID (defaults to you).
            accepted_only: Leave out follow requests still pending.

        Returns:
            List of follow relationships with their status.
        """
        uid = user_id or _me_id(client)
        return list(client.iter_pages(f"/users/{uid}/following", {"accepted_only": accepted_only}))

    @mcp.tool()
    def follow_user(user_id: str) -> dict:
        """
        Request to follow a user. The follow is pending until they accept it.

        Args:
            user_id: UUID of the user to follow.

        Returns:
            The follow relationship (status "pending").
        """
        return client.post(f"/users/{user_id}/followers")

    @mcp.tool()
    def unfollow_user(user_id: str) -> dict:
        """
        Stop following a user, or withdraw a pending follow request.

        Args:
            user_id: UUID of the user to unfollow.

        Returns:
            Confirmation.
        """
        client.delete(f"/users/{user_id}/followers/{_me_id(client)}")
        return {"unfollowed": user_id}
