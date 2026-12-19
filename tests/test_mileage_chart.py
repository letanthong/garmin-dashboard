"""Check weekly mileage units and day selection in Tk."""

from datetime import date
from itertools import pairwise

import pytest

from garmin_workouts.mileage_chart import (
    WeeklyMileageChart,
    WeeklyMileageSeries,
)


@pytest.mark.parametrize(
    ("sport", "distance", "unit"),
    [
        ("Swimming", "1250 m", "m"),
        ("Running", "1.25 km", "km"),
        ("Cycling", "1.25 km", "km"),
    ],
)
def test_weekly_distance_and_duration(root, sport, distance, unit):
    chart = WeeklyMileageChart(root, sport)
    chart.pack(fill="both", expand=True)
    root.geometry("290x160")
    root.deiconify()
    chart.load(
        WeeklyMileageSeries(
            distance_km=(0.75, 0.75, 1.25),
            duration_seconds=(1200, 1200, 2100),
            week_start=date(2026, 12, 7),
        )
    )
    root.update()

    assert chart._distance_status["text"] == f"Distance {distance}"
    assert chart._duration_status["text"] == "Duration 00:35"
    canvas = chart._canvas
    ticks = canvas.find_withtag("distance_tick")
    assert len(ticks) == 4
    assert all(
        canvas.itemcget(tick, "text").endswith(f" {unit}") for tick in ticks
    )
    assert len(canvas.find_withtag("distance_day")) == 3
    assert len(canvas.find_withtag("duration_day")) == 3

    if sport == "Swimming":
        left, _ = chart._day_axis
        canvas.event_generate("<Button-1>", x=left, y=40)
        root.update()
        assert chart._distance_status["text"] == "Distance 750 m"
        assert chart._duration_status["text"] == "Duration 00:20"

        root.geometry("144x110")
        root.update()
        assert chart._distance_status["text"] == "750 m"
        assert chart._duration_status["text"] == "00:20"
        days = canvas.find_withtag("weekday")
        for first, second in pairwise(days):
            assert canvas.bbox(first)[2] <= canvas.bbox(second)[0]
