"""Verify the Summary charts in a real Tk layout."""

import tkinter as tk
from tkinter import ttk

import pytest

from garmin_workouts.dashboard import (
    SLEEP,
    TODAYS_ACTIVITIES,
    TODAYS_STEPS,
    VO2_MAX,
    WEEKLY_ACTIVITY_TIME,
    WEEKLY_TOTALS,
    _show_summary_fields,
)
from garmin_workouts.summary_indicators import (
    ACTIVITY_COLORS,
    SLEEP_STAGES,
    ActivityDurationIndicator,
    SleepIndicator,
)
from garmin_workouts.vo2_chart import Vo2History


def test_summary_places_charts_on_right_and_stacks_pies_when_narrow(root):
    page = ttk.Frame(root)
    page.pack(fill="both", expand=True)
    values = {
        name: tk.StringVar(root, value="Example " * 12)
        for name in (
            VO2_MAX,
            TODAYS_STEPS,
            SLEEP,
            TODAYS_ACTIVITIES,
            WEEKLY_TOTALS,
            WEEKLY_ACTIVITY_TIME,
        )
    }
    rating, sleep, activity, trend = _show_summary_fields(page, values)
    rating.load(48)
    trend.load(Vo2History(2025, {10: 48}))
    sleep.load((20, 50, 25, 5))
    activity.load((10, 20, 30, 40))
    root.deiconify()
    for size in ("1200x560", "620x420", "1200x560"):
        root.geometry(size)
        root.update()
        for widget in (rating, sleep, activity, trend):
            assert widget.winfo_viewable()
            x = widget.winfo_rootx() - page.winfo_rootx()
            assert x >= page.winfo_width() / 2
            assert x + widget.winfo_width() <= page.winfo_width()
        if size == "620x420":
            assert sleep.winfo_y() + sleep.winfo_height() <= activity.winfo_y()
        else:
            assert sleep.winfo_y() == activity.winfo_y()
            assert sleep.winfo_x() + sleep.winfo_width() <= activity.winfo_x()
        assert len(rating.find_withtag("marker")) == 1
        assert len(trend.canvas.find_withtag("point")) == 1
        assert trend.year.get() == "2025"
        for chart in (sleep, activity):
            assert len(chart.find_withtag("slice")) == 4
            for label, value in zip(
                chart.find_withtag("legend"),
                chart.find_withtag("percentage"),
                strict=True,
            ):
                assert chart.bbox(label)[2] < chart.bbox(value)[0]
                assert chart.bbox(value)[3] <= chart.winfo_height()


def test_pie_colors_angles_and_values(root):
    sleep = SleepIndicator(root)
    activity = ActivityDurationIndicator(root)
    root.deiconify()
    for chart, colors in (
        (sleep, [color for _, color, _ in SLEEP_STAGES]),
        (activity, list(ACTIVITY_COLORS.values())),
    ):
        chart.pack(fill="x")
        chart.load((12.5, 50, 30, 7.5))
        root.update()
        slices = chart.find_withtag("slice")
        assert [chart.itemcget(i, "fill") for i in slices] == colors
        assert [float(chart.itemcget(i, "extent")) for i in slices] == (
            pytest.approx([-45, -180, -108, -27])
        )
        assert [
            chart.itemcget(i, "text") for i in chart.find_withtag("percentage")
        ] == ["12.5%", "50.0%", "30.0%", "7.5%"]
    assert sleep.find_withtag("stripe")
    assert not activity.find_withtag("stripe")


def test_single_activity_and_empty_pies(root):
    activity = ActivityDurationIndicator(root)
    activity.pack(fill="x")
    root.deiconify()
    root.update()
    activity.load((0, 0, 100, 0))
    (swim,) = activity.find_withtag("slice")
    assert activity.type(swim) == "oval"
    assert activity.itemcget(swim, "fill") == ACTIVITY_COLORS["Swimming"]
    assert len(activity.find_withtag("percentage")) == 4
    activity.load(None, has_duration=False)
    assert not activity.find_withtag("slice")
    assert (
        activity.itemcget("empty", "text") == "No timed activities this week"
    )
    activity.load(None)
    assert "unavailable" in activity.itemcget("empty", "text")
