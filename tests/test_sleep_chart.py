"""Check the Sleep charts and month selection in Tk."""

from datetime import date, datetime
from tkinter import ttk

import pytest

from garmin_workouts.sleep_chart import DailyHeartRate, SleepCharts, SleepNight


def test_sleep_month_shows_daily_bars_and_preserves_heart_rate(root):
    charts = SleepCharts(root)
    charts.pack(fill="both", expand=True)
    root.geometry("620x520")
    root.deiconify()
    root.update()
    heading = charts.heading
    assert heading.selector.get() == "This month"
    assert heading.selector.instate(["readonly"])
    assert "January 2000" in heading.selector["values"]
    day = date(2026, 3, 5)
    heading.select_date_range(has_custom=True)
    charts.load((day, day), {}, {day: DailyHeartRate(53, 117)})
    assert heading.selected_window == "custom"

    heading.selector.set("February 2024")
    night = SleepNight(
        datetime(2024, 2, 28, 23),
        datetime(2024, 2, 29, 7),
        28800,
        (3600, 18000, 7200, 0),
    )
    charts.load_sleep(
        (date(2024, 2, 1), date(2024, 2, 29)), {date(2024, 2, 29): night}
    )
    root.update()
    assert heading.selected_window == date(2024, 2, 1)
    assert heading.title["text"] == "Sleep in February 2024"
    assert heading.selector.winfo_viewable()
    assert heading.legend.winfo_width() >= heading.legend.winfo_reqwidth()
    assert len(charts._sleep._dates) == 29
    assert "2024-02-29" in charts._sleep._details["text"]
    bars = charts._sleep._canvas
    assert len(bars.find_withtag("calendar_day")) == 29
    assert len(bars.find_withtag("stage")) == 3
    left, top, right, bottom = bars.coords("sleep_window")
    days = bars.find_withtag("calendar_day")
    spacing = bars.coords(days[1])[0] - bars.coords(days[0])[0]
    assert right - left == pytest.approx(0.588 * spacing)
    assert bottom - top > 0.75 * bars.winfo_height()
    assert charts._heart_rate._dates == (day,)
    assert "53 bpm" in charts._heart_rate._details["text"]
    heading.select_date_range(has_custom=False)
    assert heading.selected_window == "default"
    assert "Custom" not in heading.selector["values"]


@pytest.mark.parametrize("load_while_hidden", [True, False])
def test_sleep_charts_visible_on_first_visit(root, load_while_hidden):
    tabs = ttk.Notebook(root)
    tabs.pack(fill="both", expand=True)
    tabs.add(ttk.Frame(tabs), text="Summary")
    sleep = ttk.Frame(tabs)
    tabs.add(sleep, text="Sleep")
    # The hidden tab starts small enough to require a scrollbar.
    sleep.columnconfigure(0, weight=1, minsize=100)
    sleep.rowconfigure(0, weight=1, minsize=120)
    charts = SleepCharts(sleep)
    charts.grid(row=0, column=0, sticky="nsew")
    root.update_idletasks()
    root.deiconify()
    root.update()

    if not load_while_hidden:
        tabs.select(sleep)
        root.update()
    day = date(2026, 12, 12)
    night = SleepNight(
        datetime(2026, 12, 11, 23),
        datetime(2026, 12, 12, 7),
        28800,
        (3600, 18000, 7200, 0),
    )
    charts.load((day, day), {day: night}, {day: DailyHeartRate(57, 145)})
    root.update()
    if load_while_hidden:
        tabs.select(sleep)
        root.update()

    bars = charts._sleep._canvas
    heart = charts._heart_rate._canvas

    def check_chart_sizes():
        assert bars.winfo_viewable() and heart.winfo_viewable()
        assert bars.winfo_width() == heart.winfo_width()
        assert bars.winfo_height() >= 130
        assert bars.winfo_height() > heart.winfo_height() >= 80
        details = charts._heart_rate._details
        assert details.winfo_height() == details.winfo_reqheight()

    check_chart_sizes()
    assert bars.winfo_width() == charts.winfo_width()
    assert len(bars.find_withtag("sleep_window")) == 1
    left, _, right, _ = bars.coords("sleep_window")
    assert right - left == pytest.approx(42)
    assert len(heart.find_withtag("heart_rate_point")) == 2

    scrollbar = next(
        child
        for child in charts.winfo_children()
        if isinstance(child, ttk.Scrollbar)
    )
    for size in ("850x210", "620x210"):
        root.geometry(size)
        root.update()
        assert scrollbar.winfo_viewable()
        check_chart_sizes()

    root.geometry("850x530")
    root.update()
    assert not scrollbar.winfo_viewable()
    check_chart_sizes()
