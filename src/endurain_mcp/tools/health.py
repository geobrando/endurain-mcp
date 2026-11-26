"""MCP tools for Endurain health endpoints (sleep, weight, steps, targets)."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from endurain_mcp.client import EndurainClient
from endurain_mcp.tools.utils import drop_none, page_result

_HRV_STATUS = {"BALANCED", "UNBALANCED", "LOW", "POOR"}


def register(mcp: FastMCP, client: EndurainClient) -> None:
    """Register all health-related MCP tools."""

    def _list(kind: str, page_number: int, num_records: int, start_date, end_date) -> dict:
        params = drop_none(
            page_number=page_number,
            num_records=num_records,
            start_date=start_date,
            end_date=end_date,
        )
        return page_result(client.get(f"/health/{kind}", params=params))

    def _edit(kind: str, record_id: str, payload: dict) -> dict:
        if not payload:
            raise ValueError("Supply at least one field to change")
        return client.patch_versioned(f"/health/{kind}/{record_id}", payload)

    def _delete(kind: str, record_id: str) -> dict:
        client.delete_versioned(f"/health/{kind}/{record_id}")
        return {"deleted": record_id}

    def _check_hrv(hrv_status: str | None) -> None:
        if hrv_status is not None and hrv_status not in _HRV_STATUS:
            raise ValueError(f"hrv_status must be one of {sorted(_HRV_STATUS)}")

    # ------------------------------------------------------------------
    # Sleep
    # ------------------------------------------------------------------

    @mcp.tool()
    def list_sleep(
        page_number: int = 1,
        num_records: int = 25,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict:
        """
        List sleep records, newest first.

        Args:
            page_number: Page index starting at 1.
            num_records: Records per page (max 200).
            start_date: First date to include (YYYY-MM-DD).
            end_date: Last date to include (YYYY-MM-DD).

        Returns:
            {"items", "total", "page", "next_page"}. Items omit sleep stages; use
            get_sleep for a full record.
        """
        return _list("sleep", page_number, num_records, start_date, end_date)

    @mcp.tool()
    def get_sleep(sleep_id: str) -> dict:
        """
        Get one sleep record, including its stages.

        Args:
            sleep_id: Sleep record UUID.

        Returns:
            Sleep record.
        """
        return client.get(f"/health/sleep/{sleep_id}")

    @mcp.tool()
    def create_sleep(
        date: str,
        total_sleep_seconds: int,
        deep_sleep_seconds: int | None = None,
        light_sleep_seconds: int | None = None,
        rem_sleep_seconds: int | None = None,
        awake_sleep_seconds: int | None = None,
        sleep_start_time_gmt: str | None = None,
        sleep_end_time_gmt: str | None = None,
        sleep_score_overall: int | None = None,
        hrv_status: str | None = None,
        resting_heart_rate: int | None = None,
        avg_heart_rate: int | None = None,
    ) -> dict:
        """
        Create a sleep record.

        Args:
            date: Calendar date of the sleep (YYYY-MM-DD).
            total_sleep_seconds: Total sleep in seconds.
            deep_sleep_seconds: Deep sleep in seconds.
            light_sleep_seconds: Light sleep in seconds.
            rem_sleep_seconds: REM sleep in seconds.
            awake_sleep_seconds: Awake time in seconds.
            sleep_start_time_gmt: Start instant WITH a UTC offset,
                e.g. "2026-11-25T22:45:00Z" or "2026-11-25T23:45:00+01:00".
            sleep_end_time_gmt: End instant with a UTC offset.
            sleep_score_overall: Overall score 0-100.
            hrv_status: BALANCED, UNBALANCED, LOW or POOR.
            resting_heart_rate: Resting heart rate in bpm.
            avg_heart_rate: Average heart rate during sleep in bpm.

        Returns:
            Created sleep record.
        """
        _check_hrv(hrv_status)
        payload = drop_none(
            date=date,
            total_sleep_seconds=total_sleep_seconds,
            deep_sleep_seconds=deep_sleep_seconds,
            light_sleep_seconds=light_sleep_seconds,
            rem_sleep_seconds=rem_sleep_seconds,
            awake_sleep_seconds=awake_sleep_seconds,
            sleep_start_time_gmt=sleep_start_time_gmt,
            sleep_end_time_gmt=sleep_end_time_gmt,
            sleep_score_overall=sleep_score_overall,
            hrv_status=hrv_status,
            resting_heart_rate=resting_heart_rate,
            avg_heart_rate=avg_heart_rate,
        )
        return client.post("/health/sleep", json=payload)

    @mcp.tool()
    def edit_sleep(
        sleep_id: str,
        date: str | None = None,
        total_sleep_seconds: int | None = None,
        deep_sleep_seconds: int | None = None,
        light_sleep_seconds: int | None = None,
        rem_sleep_seconds: int | None = None,
        awake_sleep_seconds: int | None = None,
        sleep_start_time_gmt: str | None = None,
        sleep_end_time_gmt: str | None = None,
        sleep_score_overall: int | None = None,
        hrv_status: str | None = None,
        resting_heart_rate: int | None = None,
    ) -> dict:
        """
        Edit a sleep record. Only the fields you supply are changed.

        Args:
            sleep_id: Sleep record UUID.
            date: New date (YYYY-MM-DD).
            total_sleep_seconds: Total sleep in seconds.
            deep_sleep_seconds: Deep sleep in seconds.
            light_sleep_seconds: Light sleep in seconds.
            rem_sleep_seconds: REM sleep in seconds.
            awake_sleep_seconds: Awake time in seconds.
            sleep_start_time_gmt: Start instant with a UTC offset.
            sleep_end_time_gmt: End instant with a UTC offset.
            sleep_score_overall: Overall score 0-100.
            hrv_status: BALANCED, UNBALANCED, LOW or POOR.
            resting_heart_rate: Resting heart rate in bpm.

        Returns:
            Updated sleep record.
        """
        _check_hrv(hrv_status)
        payload = drop_none(
            date=date,
            total_sleep_seconds=total_sleep_seconds,
            deep_sleep_seconds=deep_sleep_seconds,
            light_sleep_seconds=light_sleep_seconds,
            rem_sleep_seconds=rem_sleep_seconds,
            awake_sleep_seconds=awake_sleep_seconds,
            sleep_start_time_gmt=sleep_start_time_gmt,
            sleep_end_time_gmt=sleep_end_time_gmt,
            sleep_score_overall=sleep_score_overall,
            hrv_status=hrv_status,
            resting_heart_rate=resting_heart_rate,
        )
        return _edit("sleep", sleep_id, payload)

    @mcp.tool()
    def delete_sleep(sleep_id: str) -> dict:
        """
        Delete a sleep record.

        Args:
            sleep_id: Sleep record UUID.

        Returns:
            Confirmation.
        """
        return _delete("sleep", sleep_id)

    # ------------------------------------------------------------------
    # Weight
    # ------------------------------------------------------------------

    @mcp.tool()
    def list_weight(
        page_number: int = 1,
        num_records: int = 25,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict:
        """
        List weight records, newest first.

        Args:
            page_number: Page index starting at 1.
            num_records: Records per page (max 200).
            start_date: First date to include (YYYY-MM-DD).
            end_date: Last date to include (YYYY-MM-DD).

        Returns:
            {"items", "total", "page", "next_page"}. Weight is `weight_kg`.
        """
        return _list("weight", page_number, num_records, start_date, end_date)

    @mcp.tool()
    def get_weight(weight_id: str) -> dict:
        """
        Get one weight record.

        Args:
            weight_id: Weight record UUID.

        Returns:
            Weight record.
        """
        return client.get(f"/health/weight/{weight_id}")

    @mcp.tool()
    def create_weight(
        date: str,
        weight_kg: float,
        body_fat_percent: float | None = None,
        muscle_mass_kg: float | None = None,
        body_water_percent: float | None = None,
        bone_mass_kg: float | None = None,
        visceral_fat: float | None = None,
        metabolic_age: int | None = None,
        physique_rating: int | None = None,
    ) -> dict:
        """
        Create a weight record. BMI is derived by the server from your height.

        Args:
            date: Date (YYYY-MM-DD).
            weight_kg: Weight in kilograms.
            body_fat_percent: Body fat, 0-100.
            muscle_mass_kg: Muscle mass in kilograms.
            body_water_percent: Body water, 0-100.
            bone_mass_kg: Bone mass in kilograms.
            visceral_fat: Visceral fat rating.
            metabolic_age: Metabolic age in years.
            physique_rating: Physique rating score.

        Returns:
            Created weight record.
        """
        payload = drop_none(
            date=date,
            weight_kg=weight_kg,
            body_fat_percent=body_fat_percent,
            muscle_mass_kg=muscle_mass_kg,
            body_water_percent=body_water_percent,
            bone_mass_kg=bone_mass_kg,
            visceral_fat=visceral_fat,
            metabolic_age=metabolic_age,
            physique_rating=physique_rating,
        )
        return client.post("/health/weight", json=payload)

    @mcp.tool()
    def edit_weight(
        weight_id: str,
        date: str | None = None,
        weight_kg: float | None = None,
        body_fat_percent: float | None = None,
        muscle_mass_kg: float | None = None,
        body_water_percent: float | None = None,
        bone_mass_kg: float | None = None,
    ) -> dict:
        """
        Edit a weight record. Only the fields you supply are changed.

        Args:
            weight_id: Weight record UUID.
            date: New date (YYYY-MM-DD).
            weight_kg: Weight in kilograms.
            body_fat_percent: Body fat, 0-100.
            muscle_mass_kg: Muscle mass in kilograms.
            body_water_percent: Body water, 0-100.
            bone_mass_kg: Bone mass in kilograms.

        Returns:
            Updated weight record.
        """
        payload = drop_none(
            date=date,
            weight_kg=weight_kg,
            body_fat_percent=body_fat_percent,
            muscle_mass_kg=muscle_mass_kg,
            body_water_percent=body_water_percent,
            bone_mass_kg=bone_mass_kg,
        )
        return _edit("weight", weight_id, payload)

    @mcp.tool()
    def delete_weight(weight_id: str) -> dict:
        """
        Delete a weight record.

        Args:
            weight_id: Weight record UUID.

        Returns:
            Confirmation.
        """
        return _delete("weight", weight_id)

    # ------------------------------------------------------------------
    # Steps
    # ------------------------------------------------------------------

    @mcp.tool()
    def list_steps(
        page_number: int = 1,
        num_records: int = 25,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict:
        """
        List daily step records, newest first.

        Args:
            page_number: Page index starting at 1.
            num_records: Records per page (max 200).
            start_date: First date to include (YYYY-MM-DD).
            end_date: Last date to include (YYYY-MM-DD).

        Returns:
            {"items", "total", "page", "next_page"}.
        """
        return _list("steps", page_number, num_records, start_date, end_date)

    @mcp.tool()
    def get_steps(steps_id: str) -> dict:
        """
        Get one daily step record.

        Args:
            steps_id: Steps record UUID.

        Returns:
            Steps record.
        """
        return client.get(f"/health/steps/{steps_id}")

    @mcp.tool()
    def create_steps(date: str, steps: int) -> dict:
        """
        Create a daily step record.

        Args:
            date: Date (YYYY-MM-DD).
            steps: Number of steps.

        Returns:
            Created steps record.
        """
        return client.post("/health/steps", json={"date": date, "steps": steps})

    @mcp.tool()
    def edit_steps(steps_id: str, date: str | None = None, steps: int | None = None) -> dict:
        """
        Edit a daily step record. Only the fields you supply are changed.

        Args:
            steps_id: Steps record UUID.
            date: New date (YYYY-MM-DD).
            steps: New step count.

        Returns:
            Updated steps record.
        """
        return _edit("steps", steps_id, drop_none(date=date, steps=steps))

    @mcp.tool()
    def delete_steps(steps_id: str) -> dict:
        """
        Delete a daily step record.

        Args:
            steps_id: Steps record UUID.

        Returns:
            Confirmation.
        """
        return _delete("steps", steps_id)

    # ------------------------------------------------------------------
    # Targets
    # ------------------------------------------------------------------

    @mcp.tool()
    def get_health_targets() -> dict:
        """
        Get your health targets.

        Returns:
            {weight_kg, steps, sleep_seconds, fasting_seconds, water_ml, poop_count}.
        """
        return client.get("/health/targets")

    @mcp.tool()
    def edit_health_targets(
        steps: int | None = None,
        sleep_seconds: int | None = None,
        weight_kg: float | None = None,
        fasting_seconds: int | None = None,
        water_ml: float | None = None,
    ) -> dict:
        """
        Update your health targets. Only the fields you supply are changed.

        Args:
            steps: Daily step target.
            sleep_seconds: Nightly sleep target in seconds (max 86400).
            weight_kg: Target weight in kilograms.
            fasting_seconds: Fasting target in seconds (max 72 h).
            water_ml: Daily water target in milliliters.

        Returns:
            Updated targets.
        """
        payload = drop_none(
            steps=steps,
            sleep_seconds=sleep_seconds,
            weight_kg=weight_kg,
            fasting_seconds=fasting_seconds,
            water_ml=water_ml,
        )
        if not payload:
            raise ValueError("Supply at least one target to change")
        return client.patch_versioned("/health/targets", payload)
