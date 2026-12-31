"""Shared Garmin fields, sport filters and sleep requests."""

import math
from datetime import date, datetime, timedelta
from typing import Any

SLEEP_SUMMARY_DAYS = 31
WEIGHT_TRAINING = "Weight training"
MILEAGE_FILTERS = (
    ("Running", {"activity_type": "running"}),
    ("Cycling", {"activity_type": "cycling"}),
    ("Swimming", {"activity_type": "swimming"}),
    (WEIGHT_TRAINING, {"activity_subtype": "strength_training"}),
)


def parse_timestamp(value: str) -> datetime | None:
    if len(value) > len("YYYY-MM-DD"):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    return None


def measurement(value: Any) -> int | float | None:
    if type(value) in (int, float) and math.isfinite(value) and value >= 0:
        return value
    return None


def fetch_sleep_summaries(client: Any, start: date, end: date) -> list[Any]:
    records = []
    for offset in range(0, (end - start).days + 1, SLEEP_SUMMARY_DAYS):
        chunk_start = start + timedelta(days=offset)
        chunk_end = chunk_start + timedelta(
            days=min(SLEEP_SUMMARY_DAYS - 1, (end - chunk_start).days)
        )
        chunk = client.get_daily_sleep_summaries(chunk_start, chunk_end)
        if not isinstance(chunk, list):
            raise ValueError("Unexpected wellness data from Garmin")
        records.extend(chunk)
    return records
