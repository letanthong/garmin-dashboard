"""Scrollable, responsive year in sport for the desktop dashboard."""

from __future__ import annotations

import tkinter as tk
from calendar import day_name, month_abbr, month_name
from collections.abc import Callable
from datetime import date, timedelta
from tkinter import font, ttk

from .annual import SPLITS, SPORTS, AnnualReport, Highlights
from .summary_indicators import ACTIVITY_COLORS

_INK = "#112e49"
_MUTED = "#536980"
_LINE = "#dfe7ef"
_PAPER = "#ffffff"
_ACCENT = "#087968"
_SPORT = {**ACTIVITY_COLORS, "Other": "#63798e"}
_HEAT = ("#e6ecf2", "#a9e3ce", "#61c5a5", "#229876", "#08634f")
_MISSING = "—"


def _time(seconds: float | None, *, precise: bool = False) -> str:
    if seconds is None:
        return _MISSING
    minutes, second = divmod(round(seconds) if precise else int(seconds), 60)
    hours, minute = divmod(minutes, 60)
    if precise:
        return f"{hours}:{minute:02}:{second:02}"
    return f"{hours:,}h {minute:02}m"


def _distance(sport: str, meters: float | None) -> str:
    if meters is None:
        return _MISSING
    if sport == "Swimming":
        return f"{meters:,.0f} m"
    return f"{meters / 1000:,.2f} km"


def _number(value: float | None) -> str:
    return _MISSING if value is None else f"{value:,.0f}"


def _metrics(stats: Highlights) -> list[tuple[str, float | None, str]]:
    totals = stats.totals
    return [
        ("Training time", totals.seconds, _time(totals.seconds)),
        ("Activities", totals.count, _number(totals.count)),
        ("Active days", stats.days, f"{stats.days} / {stats.elapsed}"),
        ("Weekly average", stats.weekly_seconds, _time(stats.weekly_seconds)),
        ("Calories · kcal", totals.kcal, _number(totals.kcal)),
        ("Longest streak", stats.streak, f"{stats.streak} days"),
    ]


class AnnualSummary(ttk.Frame):
    """Keep the year controls visible while scrolling the report."""

    def __init__(self, parent: ttk.Notebook, refresh: Callable[[], None]):
        super().__init__(parent, padding=8)
        self.report: AnnualReport | None = None
        self.loaded_year = date.today().year
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 7))
        ttk.Label(bar, text="Your year in sport", font="TkHeadingFont").pack(
            side="left"
        )
        self.button = ttk.Button(bar, text="Load year", command=refresh)
        self.button.pack(side="right")
        self.year = ttk.Combobox(
            bar,
            state="readonly",
            width=6,
            values=tuple(range(self.loaded_year, 1999, -1)),
        )
        self.year.current(0)
        self.year.pack(side="right", padx=8)
        self.year.bind("<<ComboboxSelected>>", lambda _: refresh())
        self.year.bind("<MouseWheel>", lambda _: "break")
        ttk.Label(bar, text="Year").pack(side="right")

        self.canvas = tk.Canvas(
            self,
            background="#edf2f7",
            highlightthickness=0,
            takefocus=True,
            yscrollincrement=24,
            width=1,
            height=1,
        )
        scroll = ttk.Scrollbar(self, command=self.canvas.yview)
        scroll.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self._draw())
        self.canvas.bind("<MouseWheel>", self._scroll)
        self.canvas.bind("<Button-1>", lambda _: self.canvas.focus_set())
        for key, direction in (("Prior", -1), ("Next", 1)):
            self.canvas.bind(
                f"<{key}>",
                lambda _, n=direction: self.canvas.yview_scroll(n, "pages"),
            )
        self._family = font.nametofont("TkDefaultFont", root=self).actual(
            "family"
        )
        self._tips: dict[int, tuple[int, str, str]] = {}
        self._active: int | None = None
        self.canvas.bind("<Motion>", self._inspect)
        self.canvas.bind("<Leave>", self._clear)

    def load(self, report: AnnualReport) -> None:
        if self.loaded_year != report.current.end.year:
            self.canvas.yview_moveto(0)
        self.report = report
        self.loaded_year = report.current.end.year
        self.year.set(str(self.loaded_year))
        self.button.configure(text="Refresh year")
        self._draw()

    def _scroll(self, event: tk.Event) -> None:
        self._clear()
        self.canvas.yview_scroll(-3 if event.delta > 0 else 3, "units")

    def _clear(self, _: tk.Event | None = None) -> None:
        if self._active is not None:
            label, original, _ = self._tips[self._active]
            self.canvas.itemconfigure(label, text=original)
            self._active = None

    def _inspect(self, _: tk.Event) -> None:
        self._clear()
        for item in self.canvas.find_withtag("current"):
            if item in self._tips:
                self._active = item
                label, _, text = self._tips[item]
                self.canvas.itemconfigure(label, text=text)

    def _tip(self, item: int, label: int, value: str) -> None:
        self._tips[item] = label, self.canvas.itemcget(label, "text"), value

    def _text(
        self,
        x: float,
        y: float,
        text: str,
        size: int = 13,
        color: str = _INK,
        *,
        bold: bool = False,
        anchor: str = "w",
    ) -> int:
        face = (
            self._family,
            -round(size * self._scale),
            "bold" if bold else "normal",
        )
        return self.canvas.create_text(
            x, y, text=text, fill=color, anchor=anchor, font=face
        )

    def _box(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: str = _PAPER,
        tag: str = "",
    ) -> int:
        return self.canvas.create_rectangle(
            x, y, x + w, y + h, fill=color, outline="", tags=tag
        )

    def _panel(self, x: float, y: float, w: float, h: float, title: str):
        self._box(x, y, w, h)
        self._text(x + 16, y + 22, title, 16, bold=True)

    def _draw(self) -> None:
        canvas = self.canvas
        canvas.delete("all")
        self._tips.clear()
        self._active = None
        width = canvas.winfo_width()
        if width <= 1:
            return
        self._scale = min(canvas.winfo_fpixels("1i") / 96, width / 530)
        w = width / self._scale - 20
        report = self.report
        if report is None:
            self._text(
                24, 38, "Choose a year and select Load year.", 18, bold=True
            )
            self._text(
                24,
                70,
                "Explore training, best efforts and recovery "
                "alongside the previous year.",
                13,
                _MUTED,
            )
            height = 100
        else:
            y = self._hero(report, w)
            y = self._pair(report, w, y, 238, self._volume, self._pie)
            y = self._calendar(report, w, y)
            y = self._pair(report, w, y, 243, self._sports, self._comparison)
            y = self._distance_charts(report, w, y)
            y = self._pair(report, w, y, 222, self._records, self._patterns)
            height = self._recovery(report, w, y)
        canvas.scale("all", 0, 0, self._scale, self._scale)
        canvas.configure(scrollregion=(0, 0, width, height * self._scale))

    def _pair(
        self,
        report: AnnualReport,
        w: float,
        y: float,
        h: float,
        left: Callable,
        right: Callable,
    ) -> float:
        if w >= 1030:
            half = (w - 10) / 2
            left(report, 10, y, half, h)
            right(report, 20 + half, y, half, h)
        else:
            left(report, 10, y, w, h)
            y += h + 10
            right(report, 10, y, w, h)
        return y + h + 10

    def _hero(self, report: AnnualReport, w: float) -> float:
        stats = report.current
        cols = 6 if w >= 940 else 3
        h = 44 + 76 * (6 // cols)
        self._box(10, 10, w, h, _INK)
        self._box(10, 10, 5, h, "#52d7b4")
        self._text(
            28,
            34,
            f"{stats.end.year}   /   YEAR IN SPORT",
            15,
            "#71e5c4",
            bold=True,
        )
        self._text(
            w - 8, 34, f"1 Jan – {stats.end:%d %b %Y}", 14, _PAPER, anchor="e"
        )
        for i, (name, _, value) in enumerate(_metrics(stats)):
            x = 28 + (i % cols) * (w - 18) / cols
            y = 69 + (i // cols) * 76
            self._text(x, y, name, 13, "#c7d9e8")
            self._text(x, y + 28, value, 22, _PAPER, bold=True)
        y = 20 + h
        if report.incomplete or not stats.totals.count:
            note = (
                "Recorded values only. Some activity measurements are missing."
                if stats.totals.count
                else "No activities recorded in this period."
            )
            self._text(20, y + 9, note, 13, _MUTED)
            y += 28
        return y

    def _volume(
        self, r: AnnualReport, x: float, y: float, w: float, h: float
    ) -> None:
        self._panel(x, y, w, h, "Monthly training hours")
        detail = self._text(
            x + w - 16, y + 22, "Hover for time", 12, _MUTED, anchor="e"
        )
        peak = max(sum(row.values()) for row in r.months.values())
        limit = max(4, 4 * (int(peak / 14400) + 1))
        step = (w - 60) / 12
        for line in range(5):
            top = y + 191 - line * 35
            self._text(
                x + 36, top, str(line * limit // 4), 12, _MUTED, anchor="e"
            )
            self._box(x + 43, top, w - 57, 1, _LINE)
        for month in range(1, 13):
            center = x + 43 + (month - 0.5) * step
            label = month_abbr[month]
            self._text(center, y + 211, label, 12, _MUTED, anchor="center")
            bottom = y + 191
            row = r.months.get(month, {})
            for sport, seconds in row.items():
                if seconds:
                    size = seconds / 3600 / limit * 140
                    bottom -= size
                    item = self._box(
                        center - step * 0.31,
                        bottom,
                        step * 0.62,
                        size,
                        _SPORT[sport],
                        "volume",
                    )
                    self._tip(
                        item,
                        detail,
                        f"{label} · {sport} {_time(seconds)}"
                        f"  /  {_time(sum(row.values()))}",
                    )

    def _pie(
        self, r: AnnualReport, x: float, y: float, w: float, h: float
    ) -> None:
        self._panel(x, y, w, h, "Share of training time")
        total = r.current.totals.seconds
        left = x + w * 0.22
        top = y + 133
        bounds = left - 82, top - 82, left + 82, top + 82
        start = 90
        if not total:
            self._text(
                left, top, "No recorded time", 13, _MUTED, anchor="center"
            )
        for i, (sport, stats) in enumerate(r.sports.items()):
            color = _SPORT[sport]
            share = (stats.seconds or 0) / total if total else 0
            if share:
                if share == 1:
                    self.canvas.create_oval(
                        *bounds, fill=color, outline="", tags="share"
                    )
                else:
                    self.canvas.create_arc(
                        *bounds,
                        start=start,
                        extent=-360 * share,
                        fill=color,
                        outline=_PAPER,
                        tags="share",
                    )
                start -= 360 * share
            pos = y + 66 + i * 33
            col = x + w * 0.43
            self._box(col, pos - 5, 10, 10, color)
            self._text(col + 18, pos, sport)
            self._text(
                x + w - 83, pos, _time(stats.seconds), 13, _MUTED, anchor="e"
            )
            percent = f"{share:.1%}" if total else _MISSING
            self._text(x + w - 16, pos, percent, bold=True, anchor="e")

    def _calendar(self, r: AnnualReport, w: float, y: float) -> float:
        start = date(self.loaded_year, 1, 1)
        end = date(self.loaded_year, 12, 31)
        first = start - timedelta(days=start.weekday())
        columns = (end - first).days // 7 + 1
        dx = (w - 64) / columns
        dy = min(22, max(13, dx))
        h = 104 + 7 * dy
        self._panel(10, y, w, h, "Training calendar")
        hint = self._text(
            w - 6, y + 22, "Hover over a day", 13, _MUTED, anchor="e"
        )
        for day in (0, 2, 4, 6):
            self._text(
                25, y + 62 + dy * (day + 0.5), day_name[day][:3], 12, _MUTED
            )
        for offset in range((end - start).days + 1):
            day = start + timedelta(days=offset)
            x = 60 + (day - first).days // 7 * dx
            if day.day == 1:
                self._text(x, y + 47, month_abbr[day.month], 12, _MUTED)
            if day > r.current.end:
                break
            seconds = r.daily.get(day)
            if day not in r.daily:
                value, color = "Rest day", _HEAT[0]
            elif seconds is None:
                value, color = "Time unavailable", _MUTED
            else:
                level = 1 + sum(seconds >= n for n in (1800, 3600, 5400))
                value, color = _time(seconds), _HEAT[level]
            cell = self._box(
                x, y + 62 + day.weekday() * dy, dx - 2, dy - 2, color, "day"
            )
            self._tip(cell, hint, f"{day:%A, %d %b}  ·  {value}")
        for i, caption in enumerate(
            ("Rest", "< 30 min", "30–59 min", "60–89 min", "90+ min")
        ):
            x = 60 + i * 89
            self._box(x, y + h - 26, 10, 10, _HEAT[i])
            self._text(x + 15, y + h - 21, caption, 12, _MUTED)
        return y + h + 10

    def _sports(
        self, r: AnnualReport, x: float, y: float, w: float, h: float
    ) -> None:
        self._panel(x, y, w, h, "Sport breakdown")
        columns = (0.375, 0.61, 0.82, 0.967)
        self._text(x + 16, y + 54, "Sport", 12, _MUTED)
        for col, text in zip(
            columns, ("Activities", "Distance", "Time", "kcal"), strict=True
        ):
            self._text(x + w * col, y + 54, text, 12, _MUTED, anchor="e")
        for i, (sport, stats) in enumerate(r.sports.items()):
            top = y + 84 + 33 * i
            self._box(x + 16, top - 16, w - 32, 1, _LINE)
            self._box(x + 16, top - 5, 10, 10, _SPORT[sport])
            self._text(x + 34, top, sport)
            values = (
                _number(stats.count),
                _distance(sport, stats.meters),
                _time(stats.seconds),
                _number(stats.kcal),
            )
            for col, value in zip(columns, values, strict=True):
                self._text(x + w * col, top, value, anchor="e")

    def _comparison(
        self, r: AnnualReport, x: float, y: float, w: float, h: float
    ) -> None:
        self._panel(x, y, w, h, "Year over year")
        for col, stats in ((0.42, r.previous), (0.64, r.current)):
            self._text(
                x + w * col,
                y + 52,
                f"To {stats.end:%d %b %Y}",
                12,
                _MUTED,
                anchor="e",
            )
        self._text(x + w - 16, y + 52, "Change", 12, _MUTED, anchor="e")
        rows = list(
            zip(_metrics(r.previous), _metrics(r.current), strict=True)
        )
        changes = [
            (now - old) / old if old and now is not None else None
            for (_, old, _), (_, now, _) in rows
        ]
        peak = max(0.01, *(abs(v or 0) for v in changes))
        center = x + w * 0.755
        self._box(center, y + 68, 1, 158, _LINE)
        for i, ((_, _, old), (name, _, new)) in enumerate(rows):
            top = y + 79 + 27 * i
            self._text(x + 16, top, name)
            self._text(x + w * 0.42, top, old, 13, _MUTED, anchor="e")
            self._text(x + w * 0.64, top, new, bold=True, anchor="e")
            delta = changes[i]
            value, color = _MISSING, _MUTED
            if delta is not None:
                value = f"{delta:+,.1%}" if delta else "0%"
                color = _ACCENT if delta >= 0 else "#b54d27"
                if delta:
                    self._box(
                        center,
                        top - 5,
                        delta / peak * w * 0.09,
                        10,
                        color,
                        "change",
                    )
            self._text(x + w - 16, top, value, 12, color, anchor="e")

    def _distance_charts(self, r: AnnualReport, w: float, y: float) -> float:
        cols = 3 if w >= 860 else 1
        h = 46 + 150 * (3 // cols)
        self._panel(10, y, w, h, "Cumulative distance")
        self._text(
            w - 6, y + 22, "By month · separate scales", 12, _MUTED, anchor="e"
        )
        for i, (sport, series) in enumerate(r.distances.items()):
            color = _SPORT[sport]
            x = 27 + (i % cols) * w / cols
            top = y + 59 + (i // cols) * 150
            size = w / cols - 34
            self._text(x, top, sport, 14, color, bold=True)
            legend = self._text(
                x + size,
                top,
                _distance(sport, r.sports[sport].meters),
                14,
                bold=True,
                anchor="e",
            )
            bottom = top + 97
            self._box(x, bottom, size, 1, _LINE)
            for month in (1, 4, 7, 10, 12):
                self._text(
                    x + month * size / 12,
                    bottom + 17,
                    month_abbr[month],
                    12,
                    _MUTED,
                    anchor="center",
                )
            if r.sports[sport].meters is None:
                self._text(x, top + 54, "Distance unavailable", 13, _MUTED)
                continue
            points = [(x, bottom)]
            for month, total in enumerate(series, 1):
                points.append(
                    (
                        x + month * size / 12,
                        bottom - 75 * total / (series[-1] or 1),
                    )
                )
            self.canvas.create_line(
                points, fill=color, width=2, tags="distance"
            )
            for month, (px, py) in enumerate(points[1:], 1):
                dot = self.canvas.create_oval(
                    px - 4, py - 4, px + 4, py + 4, fill=color, outline=_PAPER
                )
                value = _distance(sport, series[month - 1])
                self._tip(dot, legend, f"{month_abbr[month]} · {value}")
        return y + h + 10

    def _row(
        self,
        x: float,
        y: float,
        w: float,
        label: str,
        value: str,
        detail: str = "",
        color: str = _INK,
    ) -> None:
        self._text(x + 16, y, label, 13, color)
        self._text(x + 0.69 * w, y, value, 13, bold=True, anchor="e")
        self._text(x + w - 16, y, detail, 12, _MUTED, anchor="e")

    def _records(
        self, r: AnnualReport, x: float, y: float, w: float, h: float
    ) -> None:
        self._panel(x, y, w, h, "Personal highlights")
        for i, sport in enumerate(SPORTS[:3]):
            session = r.longest.get(sport)
            self._row(
                x,
                y + 55 + i * 28,
                w,
                ("Longest run", "Longest ride", "Longest swim")[i],
                _distance(sport, session.meters if session else None),
                session.day.strftime("%d %b") if session else "",
                _SPORT[sport],
            )
        session = r.longest_session
        self._row(
            x,
            y + 139,
            w,
            "Longest training session",
            _time(session.seconds if session else None),
            session.day.strftime("%d %b") if session else "",
        )
        self._row(
            x,
            y + 167,
            w,
            "Recorded elevation gain",
            f"{r.ascent:,.0f} m" if r.ascent is not None else _MISSING,
        )
        day, peak = max(r.vo2, key=lambda pair: pair[1], default=(None, None))
        self._row(
            x,
            y + 195,
            w,
            "Highest VO₂ max",
            f"{peak:g} mL/(kg·min)" if peak else _MISSING,
            day.strftime("%d %b") if day else "",
        )

    def _patterns(
        self, r: AnnualReport, x: float, y: float, w: float, h: float
    ) -> None:
        self._panel(x, y, w, h, "Training habits")
        month, seconds = r.best_month or (0, None)
        self._row(
            x,
            y + 57,
            w,
            "Most time in a month",
            month_name[month] or _MISSING,
            _time(seconds),
        )
        span = _MISSING
        if r.best_week:
            monday, _ = r.best_week
            start = max(monday, date(self.loaded_year, 1, 1))
            end = min(monday + timedelta(days=6), r.current.end)
            span = f"{start:%d %b} – {end:%d %b}"
        self._row(
            x,
            y + 91,
            w,
            "Most time in a week",
            span,
            _time(r.best_week[1] if r.best_week else None),
        )
        self._row(
            x,
            y + 125,
            w,
            "Most frequent weekday",
            day_name[r.weekday[0]] if r.weekday else _MISSING,
            f"{r.weekday[1]} days" if r.weekday else "",
        )
        self._row(
            x, y + 159, w, "Days with multiple sports", str(r.multi_sport_days)
        )
        last = r.current.streak_end
        span = _MISSING
        if last:
            first = last - timedelta(days=r.current.streak - 1)
            span = f"{first:%d %b} – {last:%d %b}"
        self._row(
            x, y + 193, w, "Longest streak", span, f"{r.current.streak} days"
        )

    def _recovery(self, r: AnnualReport, w: float, y: float) -> float:
        self._panel(10, y, w, 133, "Fastest running splits")
        self._text(
            w - 6, y + 22, "Garmin recorded times only", 12, _MUTED, anchor="e"
        )
        for i, label in enumerate(SPLITS):
            run = r.fastest.get(label)
            x = 26 + i * w / 4
            self._text(x, y + 53, label, 13, _MUTED)
            value = _time(run.splits[label], precise=True) if run else _MISSING
            self._text(x, y + 79, value, 20, _SPORT["Running"], bold=True)
            if run:
                self._text(x, y + 105, run.day.strftime("%d %b"), 12, _MUTED)

        y += 143
        narrow = w < 820
        height = 278 if narrow else 183
        self._panel(10, y, w, height, "Health & recovery")
        hr = r.resting_hr
        for i, (name, value, samples) in enumerate(
            (
                (
                    "Average sleep",
                    _time(r.sleep.average),
                    f"{r.sleep.samples} nights",
                ),
                (
                    "Average resting HR",
                    f"{hr.average:.1f} bpm" if hr.average else _MISSING,
                    f"{hr.samples} days",
                ),
            )
        ):
            x = 26 + i * w / (2 if narrow else 4)
            self._text(x, y + 56, name, 13, _MUTED)
            self._text(x, y + 84, value, 21, bold=True)
            self._text(x, y + 111, samples, 12, _MUTED)
        self._text(
            26,
            y + height - 23,
            "Garmin may use the daily minimum when resting HR is missing.",
            12,
            _MUTED,
        )
        x = 26 if narrow else w / 2 + 10
        top = y + (154 if narrow else 56)
        self._text(x, top, "VO₂ max · mL/(kg·min)", 13, _MUTED)
        if r.vo2:
            values = [value for _, value in r.vo2]
            low, high = min(values), max(values)
            detail = self._text(
                w - 8,
                top,
                f"{values[0]:g}  →  {values[-1]:g}"
                if len(values) > 1
                else f"{values[0]:g}",
                15,
                _ACCENT,
                bold=True,
                anchor="e",
            )
            points = []
            for day, value in r.vo2:
                fraction = (day.timetuple().tm_yday - 1) / max(
                    1, r.current.elapsed - 1
                )
                px = x + (w - x - 12) * fraction
                py = (
                    top
                    + 50
                    - 50 * (value - (low + high) / 2) / max(1, high - low)
                )
                points.append((px, py))
            if len(points) > 1:
                self.canvas.create_line(points, fill=_ACCENT, width=2)
            for (px, py), (day, value) in zip(points, r.vo2, strict=True):
                dot = self.canvas.create_oval(
                    px - 3, py - 3, px + 3, py + 3, fill=_ACCENT, outline=""
                )
                self._tip(dot, detail, f"{day:%d %b} · {value:g}")
        else:
            self._text(x, top + 40, "No readings", 14, _MUTED)
        return y + height + 10
