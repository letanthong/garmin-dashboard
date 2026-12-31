"""Calendar comparisons, sport grouping and annual chart rendering."""

from contextlib import nullcontext
from datetime import date
from tkinter import ttk
from unittest.mock import Mock, call

import pytest

from garmin_workouts import dashboard
from garmin_workouts.annual import Recovery, Totals, fetch_annual_report
from garmin_workouts.annual_view import AnnualSummary
from garmin_workouts.summary_indicators import ACTIVITY_COLORS


def _client(*records):
    client = Mock()

    def get(path, *, params):
        if params["start"]:
            return []
        category = params.get("activityType") or params.get("activitySubType")
        return [r for r in records if not category or r["group"] == category]

    client.get.side_effect = get
    client.get_daily_sleep_summaries.return_value = []
    client.get_daily_summaries.return_value = {"data": []}
    return client


def _activity(identifier, day, group="running", **fields):
    return {
        "activityId": identifier,
        "group": group,
        "startTimeLocal": day + " 10:00:00",
        "duration": 3600,
        "calories": 500,
        "distance": 10000,
        "elevationGain": 45,
        **fields,
    }


@pytest.fixture
def report():
    run = _activity(1, "2024-01-30", fastestSplit_5000=1440, vO2MaxValue=48)
    client = _client(
        _activity(
            10,
            "2024-02-01",
            "cycling",
            distance=70000,
            duration=9000,
            fastestSplit_5000=450,
        ),
        run,
        run,
        _activity(2, "2024-01-31", "strength_training", distance=0),
        _activity(3, "2024-01-31", "swimming", distance=1500),
        _activity(4, "2024-02-01", "walking"),
        _activity(
            5,
            "2024-02-08",
            distance=21800,
            fastestSplit_5000=1210,
            fastestSplit_10000=2570,
            fastestSplit_21098=5800,
            vO2MaxValue=52,
        ),
        _activity(6, "2023-02-28"),
        _activity(7, "2024-02-16", isParent=True),
        _activity(8, "2024-02-16", parent=True),
        _activity(9, "bad"),
    )
    return fetch_annual_report(client, date(2026, 1, 1), 2024)


def test_full_year(report):
    assert report.current.end == date(2024, 12, 31)
    assert report.previous.end == date(2023, 12, 31)
    assert report.current.totals == Totals(6, 27000, 113300, 3000)
    assert report.current.days == 4
    assert report.current.weekly_seconds == pytest.approx(27000 * 7 / 366)
    assert report.current.streak == 3
    assert report.current.streak_end == date(2024, 2, 1)
    assert report.previous.totals.count == 1
    assert report.multi_sport_days == 2
    assert report.weekday == (3, 2)
    assert report.ascent == 270
    assert report.best_week == (date(2024, 1, 29), 23400)
    assert report.best_month == (2, 16200)
    assert report.sports["Other"].count == 1
    assert report.sports["Weight training"].count == 1
    assert report.sports["Swimming"].meters == 1500
    assert report.distances["Running"] == [10000] + [31800] * 11
    assert report.months[2]["Cycling"] == 9000
    assert report.daily[date(2024, 1, 31)] == 7200
    assert report.longest["Running"].meters == 21800
    assert report.longest_session.sport == "Cycling"
    assert report.fastest["5K"].splits["5K"] == 1210
    assert set(report.fastest) == {"5K", "10K", "Half marathon"}
    assert report.vo2 == [(date(2024, 1, 30), 48), (date(2024, 2, 8), 52)]


def test_leap_day_and_recovery():
    client = _client(
        _activity(
            1,
            "2024-02-29",
            duration=None,
            calories=-1,
            distance=float("nan"),
            fastestSplit_5000=True,
        ),
        _activity(2, "2024-03-01"),
        _activity(3, "2023-03-01"),
        _activity(4, "2023-02-28"),
    )
    client.get_daily_summaries.return_value = {
        "data": [
            {"calendarDate": "2024-01-01", "heartRate": {"restingValue": 50}},
            {"calendarDate": "2024-01-02", "heartRate": {"restingValue": 54}},
            {"calendarDate": "2024-02-29", "heartRate": {"restingValue": 0}},
            {"calendarDate": "2024-03-01", "heartRate": {"restingValue": 80}},
        ]
    }
    client.get_daily_sleep_summaries.return_value = [
        {"calendarDate": "2024-01-12", "sleepTimeSeconds": 28800},
        {"calendarDate": "2024-02-01", "sleepTimeSeconds": 25200},
        {"calendarDate": "2024-02-02", "sleepTimeSeconds": 0},
        {"calendarDate": "2023-11-12", "sleepTimeSeconds": 20000},
    ]
    end = date(2024, 2, 29)
    result = fetch_annual_report(client, end, 2024)
    assert result.previous.end == date(2023, 2, 28)
    assert result.previous.totals.count == 1
    assert result.current.totals == Totals(1, None, None, None)
    assert result.incomplete
    assert result.daily == {end: None}
    assert not result.fastest
    assert result.sleep == Recovery(27000, 2)
    assert result.resting_hr == Recovery(52, 2)
    assert client.get_daily_sleep_summaries.call_args_list == [
        call(date(2024, 1, 1), date(2024, 1, 31)),
        call(date(2024, 2, 1), end),
    ]
    client.get_daily_summaries.assert_called_once_with(date(2024, 1, 1), end)
    assert any(
        c.kwargs["params"]["endDate"] == "2023-02-28"
        for c in client.get.call_args_list
    )
    assert list(result.months) == [1, 2]


def _view(root):
    book = ttk.Notebook(root)
    book.pack(fill="both", expand=True)
    refresh = Mock()
    view = AnnualSummary(book, refresh)
    book.add(view, text="Annual Summary")
    root.deiconify()
    root.update()
    view.button.invoke()
    refresh.assert_called_once_with()
    view.year.current(1)
    view.year.event_generate("<<ComboboxSelected>>")
    root.update()
    assert refresh.call_count == 2
    return view


def _labels(canvas):
    return [
        canvas.itemcget(i, "text")
        for i in canvas.find_all()
        if canvas.type(i) == "text"
    ]


def test_annual_charts(root, report):
    view = _view(root)
    view.load(report)
    canvas = view.canvas
    for width in (610, 1240):
        root.geometry(f"{width}x560")
        root.update()
        assert view.year.get() == "2024"
        assert len(canvas.find_withtag("day")) == 366
        assert len(canvas.find_withtag("share")) == 5
        assert len(canvas.find_withtag("distance")) == 3
        assert canvas.find_withtag("change")
        colors = {
            canvas.itemcget(i, "fill") for i in canvas.find_withtag("volume")
        }
        assert set(ACTIVITY_COLORS.values()) < colors
        labels = _labels(canvas)
        assert "1,500 m" in labels
        assert "0:20:10" in labels
        assert "48  →  52" in labels
        assert "steps" not in " ".join(labels).lower()
        assert canvas.yview()[1] < 1
        assert canvas.bbox("all")[2] <= canvas.winfo_width()


def test_empty_year_and_single_sport(root):
    view = _view(root)
    end = date(2025, 1, 2)
    view.load(fetch_annual_report(_client(), end, 2025))
    assert "No activities recorded in this period." in _labels(view.canvas)
    assert len(view.canvas.find_withtag("day")) == 2
    assert not view.canvas.find_withtag("share")
    client = _client(_activity(1, "2025-01-01"))
    view.load(fetch_annual_report(client, end, 2025))
    assert "100.0%" in _labels(view.canvas)
    assert view.canvas.type("share") == "oval"
    assert not view.canvas.find_withtag("change")


def test_dashboard_retains_report_on_failure(root, monkeypatch, report):
    monkeypatch.setattr(dashboard.tk, "Tk", lambda: root)
    monkeypatch.setattr(root, "mainloop", lambda: None)
    monkeypatch.setattr(dashboard, "discover_key", lambda _: "fake")
    monkeypatch.setattr(
        dashboard, "authenticated_client", lambda *_: nullcontext(_client())
    )
    load = Mock(side_effect=[report, ValueError("unavailable")])
    monkeypatch.setattr(dashboard, "fetch_annual_report", load)
    dashboard.run_dashboard(None, 1, False)
    frame = root.winfo_children()[0]
    book = next(
        w for w in frame.winfo_children() if isinstance(w, ttk.Notebook)
    )
    annual = next(
        w for w in book.winfo_children() if isinstance(w, AnnualSummary)
    )
    assert book.tab(annual, "text") == "Annual Summary"
    book.select(annual)
    root.update()
    for year in (2024, 2023):
        annual.year.set(str(year))
        annual.button.invoke()
        assert annual.year.instate(["disabled"])
        root.after(200)
        root.update()
        assert annual.report is report
        assert annual.year.get() == "2024"
        assert not annual.button.instate(["disabled"])
        assert load.call_args.args[-1] == year


def test_large_year_labels(root):
    client = _client(
        *(
            _activity(i, "2024-01-05", "strength_training", duration=9000)
            for i in range(1, 501)
        )
    )
    view = _view(root)
    view.load(fetch_annual_report(client, date(2024, 12, 31), 2024))
    canvas = view.canvas
    for width in (590, 1150, 1300):
        root.geometry(f"{width}x560")
        root.update()
        for item in canvas.find_all():
            if canvas.type(item) != "text":
                continue
            x, y, right, bottom = canvas.bbox(item)
            for other in canvas.find_overlapping(
                x + 2, y + 3, right - 2, bottom - 3
            ):
                if canvas.type(other) == "text" and other != item:
                    pytest.fail(
                        f"{canvas.itemcget(item, 'text')} overlaps "
                        f"{canvas.itemcget(other, 'text')} at {width}px"
                    )
