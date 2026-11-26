"""MCP tools for Endurain gear endpoints."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from endurain_mcp.client import EndurainClient
from endurain_mcp.tools.utils import drop_none, page_result

GEAR_TYPES = (
    "bike",
    "shoes",
    "wetsuit",
    "racquet",
    "ski",
    "snowboard",
    "windsurf",
    "water_sports_board",
)


def _money(value: float | None) -> str | None:
    """Endurain takes prices as decimal strings with two decimals, e.g. "129.90"."""
    return None if value is None else f"{value:.2f}"


def _km_to_m(km: float | None) -> float | None:
    return None if km is None else float(km) * 1000


def register(mcp: FastMCP, client: EndurainClient) -> None:
    """Register all gear-related MCP tools."""

    def _resolve_gear_id(gear_id: str | None, nickname: str | None) -> str:
        if gear_id:
            return gear_id
        if not nickname:
            raise ValueError("Provide gear_id or nickname")
        matches = [
            g
            for g in client.iter_pages("/gears", {"nickname_contains": nickname})
            if (g.get("nickname") or "").casefold() == nickname.casefold()
        ]
        if not matches:
            raise ValueError(f"No gear with nickname '{nickname}'")
        if len(matches) > 1:
            raise ValueError(f"Several gears are named '{nickname}'; pass gear_id instead")
        return matches[0]["id"]

    @mcp.tool()
    def list_gears(
        page_number: int = 1,
        num_records: int = 25,
        active: bool | None = None,
        gear_type: str | None = None,
        nickname_contains: str | None = None,
    ) -> dict:
        """
        List your gear with pagination.

        Args:
            page_number: Page index starting at 1.
            num_records: Records per page (max 200).
            active: Only active (true) or retired (false) gear.
            gear_type: One of bike, shoes, wetsuit, racquet, ski, snowboard, windsurf,
                water_sports_board.
            nickname_contains: Substring search on the nickname.

        Returns:
            {"items", "total", "page", "next_page"}. Distances are meters.
        """
        params = drop_none(
            page_number=page_number,
            num_records=num_records,
            active=active,
            gear_type=gear_type,
            nickname_contains=nickname_contains,
        )
        return page_result(client.get("/gears", params=params))

    @mcp.tool()
    def get_gear(gear_id: str) -> dict:
        """
        Get one gear item with its usage totals.

        Args:
            gear_id: Gear UUID.

        Returns:
            Gear object.
        """
        return client.get(f"/gears/{gear_id}")

    @mcp.tool()
    def create_gear(
        nickname: str,
        gear_type: str,
        brand: str | None = None,
        model: str | None = None,
        acquired_on: str | None = None,
        initial_km: float | None = None,
        purchase_value: float | None = None,
        active: bool | None = None,
    ) -> dict:
        """
        Create a gear item.

        Args:
            nickname: Display name, e.g. "Pegasus 41".
            gear_type: One of bike, shoes, wetsuit, racquet, ski, snowboard, windsurf,
                water_sports_board.
            brand: Brand name.
            model: Model name.
            acquired_on: Date acquired (YYYY-MM-DD).
            initial_km: Distance already on the gear before tracking, in kilometers.
            purchase_value: Price in your currency setting, e.g. 129.90.
            active: Whether the gear is in use (default true).

        Returns:
            Created gear object.
        """
        if gear_type not in GEAR_TYPES:
            raise ValueError(f"gear_type must be one of {', '.join(GEAR_TYPES)}")
        payload = drop_none(
            nickname=nickname,
            gear_type=gear_type,
            brand=brand,
            model=model,
            acquired_on=acquired_on,
            initial_distance=_km_to_m(initial_km),
            purchase_value=_money(purchase_value),
            active=active,
        )
        return client.post("/gears", json=payload)

    @mcp.tool()
    def edit_gear(
        gear_id: str | None = None,
        current_nickname: str | None = None,
        nickname: str | None = None,
        brand: str | None = None,
        model: str | None = None,
        acquired_on: str | None = None,
        active: bool | None = None,
        initial_km: float | None = None,
        purchase_value: float | None = None,
    ) -> dict:
        """
        Edit a gear item. Only the fields you supply are changed.

        Identify the gear by gear_id or by its exact current_nickname.

        Args:
            gear_id: Gear UUID.
            current_nickname: The gear's current nickname, used when gear_id is unknown.
            nickname: New nickname.
            brand: New brand.
            model: New model.
            acquired_on: New acquisition date (YYYY-MM-DD).
            active: Set false to retire the gear.
            initial_km: Distance before tracking, in kilometers.
            purchase_value: Price in your currency setting, e.g. 129.90.

        Returns:
            Updated gear object.
        """
        gid = _resolve_gear_id(gear_id, current_nickname)
        payload = drop_none(
            nickname=nickname,
            brand=brand,
            model=model,
            acquired_on=acquired_on,
            active=active,
            initial_distance=_km_to_m(initial_km),
            purchase_value=_money(purchase_value),
        )
        if not payload:
            raise ValueError("Supply at least one field to change")
        return client.patch_versioned(f"/gears/{gid}", payload)

    @mcp.tool()
    def delete_gear(gear_id: str | None = None, nickname: str | None = None) -> dict:
        """
        Delete a gear item, identified by gear_id or exact nickname.

        Deletion runs in the background; activities that used the gear are unlinked.

        Args:
            gear_id: Gear UUID.
            nickname: Exact gear nickname.

        Returns:
            Deletion status from the server.
        """
        gid = _resolve_gear_id(gear_id, nickname)
        return client.delete_versioned(f"/gears/{gid}") or {"deleted": gid}

    @mcp.tool()
    def list_gear_components(gear_id: str, active: bool | None = None) -> list[dict]:
        """
        List the components of a gear item (chain, tyres, ...), with their wear.

        Args:
            gear_id: Parent gear UUID.
            active: Only active (true) or retired (false) components.

        Returns:
            List of components. An empty list also means the gear does not exist.
        """
        return list(client.iter_pages(f"/gears/{gear_id}/components", drop_none(active=active)))

    @mcp.tool()
    def list_gear_component_types() -> dict:
        """
        List the component types valid for each gear type.

        Returns:
            The server's component type catalogue.
        """
        return client.get("/gear-components/types")

    @mcp.tool()
    def create_gear_component(
        gear_id: str,
        type: str,
        brand: str,
        model: str,
        purchase_date: str | None = None,
        retired_date: str | None = None,
        expected_usage: int | None = None,
        purchase_value: float | None = None,
    ) -> dict:
        """
        Add a component to a gear item.

        Args:
            gear_id: Parent gear UUID.
            type: Component type valid for the gear (see list_gear_component_types).
            brand: Component brand.
            model: Component model.
            purchase_date: Purchase date (YYYY-MM-DD).
            retired_date: Retirement date (YYYY-MM-DD).
            expected_usage: Wear threshold: meters for distance-tracked gear, seconds
                for time-tracked gear.
            purchase_value: Price in your currency setting, e.g. 34.99.

        Returns:
            Created component.
        """
        payload = drop_none(
            gear_id=gear_id,
            type=type,
            brand=brand,
            model=model,
            purchase_date=purchase_date,
            retired_date=retired_date,
            expected_usage=expected_usage,
            purchase_value=_money(purchase_value),
        )
        return client.post("/gear-components", json=payload)

    @mcp.tool()
    def delete_gear_component(component_id: str) -> dict:
        """
        Delete a gear component.

        Args:
            component_id: Component UUID.

        Returns:
            Confirmation.
        """
        client.delete_versioned(f"/gear-components/{component_id}")
        return {"deleted": component_id}

    @mcp.tool()
    def get_activities_by_gear(gear_id: str, page_number: int = 1, num_records: int = 25) -> dict:
        """
        List your activities recorded with a gear item.

        Args:
            gear_id: Gear UUID.
            page_number: Page index starting at 1.
            num_records: Records per page (max 200).

        Returns:
            {"items", "total", "page", "next_page"}.
        """
        params = {"gear_id": gear_id, "page_number": page_number, "num_records": num_records}
        return page_result(client.get("/activities", params=params))
