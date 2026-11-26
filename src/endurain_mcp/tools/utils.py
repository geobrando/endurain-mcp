"""Shared helpers for tool modules."""

from __future__ import annotations

from endurain_mcp.client import EndurainClient


def me_id(client: EndurainClient) -> str:
    """Return the authenticated user's UUID via /profile."""
    me = client.get("/profile")
    return me["id"]


def format_pace(pace_s_per_m: float | None) -> str | None:
    """Convert pace in seconds/metre to a 'mm:ss /km' string."""
    if pace_s_per_m is None:
        return None
    total_s = round(pace_s_per_m * 1000)
    return f"{total_s // 60}:{total_s % 60:02d} /km"


def drop_none(**fields: object) -> dict:
    """Build a request body from the fields that were actually supplied."""
    return {k: v for k, v in fields.items() if v is not None}


def page_result(body: dict | None, enrich=None) -> dict:
    """Normalise a numbered page (`items`, `total`, `page`, `next`) for tool output."""
    body = body or {}
    items = body.get("items") or []
    if enrich:
        items = [enrich(i) for i in items]
    return {
        "items": items,
        "total": body.get("total"),
        "page": body.get("page"),
        "next_page": body.get("next"),
    }
