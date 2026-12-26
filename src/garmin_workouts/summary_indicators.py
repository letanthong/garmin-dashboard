"""Summary charts for VO₂ max, sleep stages and weekly activity time."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from itertools import pairwise
from tkinter import font, ttk

type Percentages = tuple[float, ...]


@dataclass(frozen=True)
class _Band:
    end: float
    label: str
    color: str


VO2_LEVELS = (
    _Band(40.5, "Poor", "#bf364b"),
    _Band(44, "Fair", "#d47a23"),
    _Band(48.3, "Good", "#2b8a52"),
    _Band(54, "Excellent", "#2b6cb0"),
    _Band(100, "Superior", "#7746a6"),
)
SLEEP_STAGES = (
    ("Deep", "#2b6cb0", False),
    ("Light", "#2b8a52", False),
    ("REM", "#7746a6", False),
    ("Awake", "#e1e5eb", True),
)
ACTIVITY_COLORS = {
    "Running": "#2b8a52",
    "Cycling": "#7746a6",
    "Swimming": "#2b6cb0",
    "Weight training": "#d47a23",
}
_ACTIVITY_GROUPS = (
    ("Running", ACTIVITY_COLORS["Running"], False),
    ("Cycling", ACTIVITY_COLORS["Cycling"], False),
    ("Swimming", ACTIVITY_COLORS["Swimming"], False),
    ("Weight training & other", ACTIVITY_COLORS["Weight training"], False),
)


def vo2_rating(value: int | float) -> str:
    """Return the rating for a VO₂ max reading."""
    return next(
        (band.label for band in VO2_LEVELS if value < band.end),
        VO2_LEVELS[-1].label,
    )


class _SummaryCanvas(tk.Canvas):
    def __init__(self, parent: ttk.Frame) -> None:
        style = ttk.Style(parent)
        super().__init__(
            parent,
            width=1,
            highlightthickness=0,
            background=style.lookup("TFrame", "background"),
        )
        self._font = font.nametofont("TkDefaultFont", root=parent)
        self._text_color = style.lookup("TLabel", "foreground") or "#19253a"
        self.bind("<Configure>", lambda _: self._draw())

    def _draw(self) -> None:
        raise NotImplementedError


class Vo2Indicator(_SummaryCanvas):
    """Show the latest VO₂ max within equal-width rating bands."""

    _ticks = (0, *(band.end for band in VO2_LEVELS))

    def __init__(self, parent: ttk.Frame) -> None:
        """Use rating thresholds as tick labels."""
        super().__init__(parent)
        self._marker: int | float | None = None
        self.configure(height=33 + 2 * self._font.metrics("linespace"))

    @classmethod
    def _position(cls, value: float) -> float:
        """Map a value to its position on the evenly spaced scale."""
        for index, (start, end) in enumerate(pairwise(cls._ticks)):
            if value <= end:
                fraction = (max(value, start) - start) / (end - start)
                return (index + fraction) / (len(cls._ticks) - 1)
        return 1.0

    def load(self, value: int | float | None) -> None:
        """Position the marker or hide it for a missing reading."""
        self._marker = value
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        left = self._font.measure("0") // 2 + 5
        right = self.winfo_width() - self._font.measure("100") // 2 - 2
        if right <= left:
            return

        def x_at(value: float) -> float:
            return left + self._position(value) * (right - left)

        top, bottom = 8, 24
        start = 0.0
        for band in VO2_LEVELS:
            self.create_rectangle(
                x_at(start),
                top,
                x_at(band.end),
                bottom,
                fill=band.color,
                outline="",
                tags=("band", band.label),
            )
            start = band.end

        for value in self._ticks:
            self.create_text(
                x_at(value),
                bottom + 5,
                text=str(value),
                anchor="n",
                fill=self._text_color,
                tags="tick",
            )
        if self._marker is not None:
            x = x_at(self._marker)
            self.create_line(x, top - 4, x, bottom + 3, width=5, fill="white")
            self.create_line(
                x,
                top - 4,
                x,
                bottom + 3,
                width=2,
                fill="#19253a",
                tags="marker",
            )

        line_height = self._font.metrics("linespace")
        legend_y = bottom + line_height + 12
        x = left
        for band in VO2_LEVELS:
            entry_width = self._font.measure(band.label) + 13
            if x > left and x + entry_width > self.winfo_width() - 3:
                x = left
                legend_y += line_height + 4
            self.create_rectangle(
                x,
                legend_y - 4,
                x + 8,
                legend_y + 4,
                fill=band.color,
                outline="",
                tags=("legend_swatch", band.label),
            )
            self.create_text(
                x + 13,
                legend_y,
                text=band.label,
                anchor="w",
                fill=self._text_color,
                tags="legend",
            )
            x += entry_width + 10
        height = legend_y + line_height // 2 + 5
        if int(self.cget("height")) != height:
            self.configure(height=height)


class _PercentagePie(_SummaryCanvas):
    def __init__(
        self,
        parent: ttk.Frame,
        title: str,
        groups: tuple[tuple[str, str, bool], ...],
        *,
        empty: str,
    ) -> None:
        super().__init__(parent)
        self._title = title
        self._groups = groups
        self._empty = empty
        self._percentages: Percentages | None = None
        line = self._font.metrics("linespace")
        self._diameter = 9 * line
        self._top = line + 10
        self._row_height = line + 4
        self.minimum_width = (
            max(self._font.measure(name) for name, _, _ in groups)
            + self._font.measure("100.0%")
            + 36
        )
        self.configure(
            height=self._top
            + self._diameter
            + 10
            + self._row_height * len(groups)
        )

    def load(self, percentages: Percentages | None) -> None:
        """Display percentages in the order of the configured groups."""
        self._percentages = percentages
        self._draw()

    def _slice(
        self,
        bounds: tuple[float, float, float, float],
        angle: float,
        extent: float,
        color: str,
        name: str,
        striped: bool,
    ) -> None:
        def paint(fill: str, tag: str, stipple: str = "") -> None:
            # Tk treats a full 360-degree arc as an empty arc.
            if extent == -360:
                self.create_oval(
                    *bounds,
                    fill=fill,
                    stipple=stipple,
                    outline="",
                    tags=(tag, name),
                )
            else:
                self.create_arc(
                    *bounds,
                    start=angle,
                    extent=extent,
                    fill=fill,
                    outline=self["background"],
                    stipple=stipple,
                    tags=(tag, name),
                )

        paint(color, "slice")
        if striped:
            paint("#929cab", "stripe", "gray25")

    def _draw(self) -> None:
        self.delete("all")
        width = self.winfo_width()
        if width <= 1:
            return
        center = width / 2
        self.create_text(
            center,
            1,
            text=self._title,
            anchor="n",
            font="TkHeadingFont",
            fill=self._text_color,
            tags="title",
        )
        if not self._percentages or not any(self._percentages):
            self.create_text(
                center,
                self._top + self._diameter / 2,
                text=self._empty,
                width=width - 1,
                justify="center",
                fill=self._text_color,
                tags="empty",
            )
            return

        radius = min(self._diameter, width - 2) / 2
        bounds = (
            center - radius,
            self._top,
            center + radius,
            self._top + 2 * radius,
        )
        angle = 90.0
        legend_width = max(self.minimum_width, self._diameter + 48)
        left = max(4, center - legend_width / 2)
        legend_y = self._top + 2 * radius + 8 + self._row_height / 2
        for (name, color, striped), value in zip(
            self._groups, self._percentages, strict=True
        ):
            if value > 0:
                extent = -360 * value / 100
                self._slice(bounds, angle, extent, color, name, striped)
                angle += extent

            swatch = (left, legend_y - 5, left + 10, legend_y + 5)
            self.create_rectangle(
                *swatch, fill=color, outline="", tags=("legend_swatch", name)
            )
            if striped:
                self.create_rectangle(
                    *swatch,
                    fill="#929cab",
                    stipple="gray25",
                    outline="",
                    tags="stripe",
                )
            self.create_text(
                left + 16,
                legend_y,
                text=name,
                anchor="w",
                fill=self._text_color,
                tags="legend",
            )
            self.create_text(
                width - left,
                legend_y,
                text=f"{value:.1f}%",
                anchor="e",
                fill=self._text_color,
                tags="percentage",
            )
            legend_y += self._row_height


class SleepIndicator(_PercentagePie):
    """Display the share of sleep time spent in each stage."""

    def __init__(self, parent: ttk.Frame) -> None:
        """Use the same stage colors as the sleep chart."""
        super().__init__(
            parent,
            "Sleep stages",
            SLEEP_STAGES,
            empty="Sleep stage percentages unavailable",
        )


class ActivityDurationIndicator(_PercentagePie):
    """Display the distribution of weekly activity time."""

    def __init__(self, parent: ttk.Frame) -> None:
        """Group miscellaneous activities with weight training."""
        super().__init__(
            parent,
            "Weekly activity time",
            _ACTIVITY_GROUPS,
            empty="Activity duration percentages unavailable",
        )

    def load(
        self, percentages: Percentages | None, *, has_duration: bool = True
    ) -> None:
        """Distinguish a week without activity from missing data."""
        self._empty = (
            "No timed activities this week"
            if has_duration is False
            else "Activity duration percentages unavailable"
        )
        super().load(percentages)
