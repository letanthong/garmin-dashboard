"""Aggregate a local calendar year of training and recovery."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from statistics import fmean
from typing import Any

from .dashboard_data import (
    MILEAGE_FILTERS,
    fetch_sleep_summaries,
    measurement,
    parse_timestamp,
)
from .export import activity_id, iter_activities

SPORTS = (*(name for name, _ in MILEAGE_FILTERS), "Other")
SPLITS = {"5K": 5000, "10K": 10000, "Half marathon": 21098, "Marathon": 42195}


@dataclass(frozen=True)
class Session:
    """One local activity or multisport leg."""

    start: datetime
    sport: str
    seconds: float | None
    meters: float | None
    kcal: float | None
    ascent: float | None
    vo2: float | None
    splits: dict[str, float]

    @property
    def day(self) -> date:
        return self.start.date()


@dataclass(frozen=True)
class Totals:
    count: int
    seconds: float | None
    meters: float | None
    kcal: float | None


@dataclass(frozen=True)
class Highlights:
    end: date
    totals: Totals
    days: int
    streak: int
    streak_end: date | None

    @property
    def elapsed(self) -> int:
        return self.end.timetuple().tm_yday

    @property
    def weekly_seconds(self) -> float | None:
        if self.totals.seconds is None:
            return None
        return self.totals.seconds * 7 / self.elapsed


@dataclass(frozen=True)
class Recovery:
    average: float | None
    samples: int


@dataclass(frozen=True)
class AnnualReport:
    """Annual totals, chart series and dated best efforts."""

    current: Highlights
    previous: Highlights
    sports: dict[str, Totals]
    months: dict[int, dict[str, float]]
    daily: dict[date, float | None]
    distances: dict[str, list[float]]
    longest: dict[str, Session]
    longest_session: Session | None
    fastest: dict[str, Session]
    best_week: tuple[date, float] | None
    best_month: tuple[int, float] | None
    weekday: tuple[int, int] | None
    multi_sport_days: int
    ascent: float | None
    vo2: list[tuple[date, float]]
    sleep: Recovery
    resting_hr: Recovery
    incomplete: bool


def _sessions(client: Any, end: date, *, classify: bool) -> list[Session]:
    start = end.replace(month=1, day=1)
    period = dict(start_date=start.isoformat(), end_date=end.isoformat())
    records = {}
    for item in iter_activities(client, **period):
        if item.get("isParent") is True or item.get("parent") is True:
            continue
        raw = item.get("startTimeLocal")
        stamp = parse_timestamp(raw) if isinstance(raw, str) else None
        if stamp and start <= stamp.date() <= end:
            records[activity_id(item["activityId"])] = (
                stamp.replace(tzinfo=None),
                item,
            )

    # Use Garmin's own subtype membership, as in Mileage. The previous
    # period needs only headline totals, so skip extra searches.
    groups = {}
    if classify and records:
        for sport, filters in MILEAGE_FILTERS:
            for item in iter_activities(client, **period, **filters):
                groups.setdefault(activity_id(item["activityId"]), sport)

    sessions = []
    for identifier, (stamp, item) in records.items():
        sport = groups.get(identifier, "Other")
        splits = {}
        if sport == "Running":
            for label, meters in SPLITS.items():
                seconds = measurement(item.get(f"fastestSplit_{meters}"))
                if seconds:
                    splits[label] = seconds
        sessions.append(
            Session(
                stamp,
                sport,
                measurement(item.get("duration")),
                measurement(item.get("distance")),
                measurement(item.get("calories")),
                measurement(item.get("elevationGain")),
                measurement(item.get("vO2MaxValue")) or None,
                splits,
            )
        )
    return sorted(sessions, key=lambda session: session.start)


def _recorded(values: Iterable[float | None]) -> float | None:
    numbers = [v for v in values if v is not None]
    return sum(numbers) if numbers else None


def _totals(sessions: list[Session]) -> Totals:
    if not sessions:
        return Totals(0, 0, 0, 0)
    return Totals(
        len(sessions),
        _recorded(s.seconds for s in sessions),
        _recorded(s.meters for s in sessions),
        _recorded(s.kcal for s in sessions),
    )


def _highlights(sessions: list[Session], end: date) -> Highlights:
    days = sorted({s.day for s in sessions})
    streak = longest = 0
    last = streak_end = None
    for day in days:
        if last is None or (day - last).days != 1:
            streak = 0
        streak += 1
        if streak > longest:
            longest, streak_end = streak, day
        last = day
    return Highlights(end, _totals(sessions), len(days), longest, streak_end)


def _average(records: list[Any], end: date, *fields: str) -> Recovery:
    daily = {}
    for row in records:
        if not isinstance(row, dict):
            continue
        try:
            day = date.fromisoformat(str(row.get("calendarDate")))
        except ValueError:
            continue
        value = row
        for field in fields:
            value = value.get(field) if isinstance(value, dict) else None
        if day.year == end.year and day <= end and measurement(value):
            daily[day] = value
    return Recovery(fmean(daily.values()) if daily else None, len(daily))


def fetch_annual_report(client: Any, today: date, year: int) -> AnnualReport:
    """Compare through the same calendar date, clamping leap day."""
    start = date(year, 1, 1)
    end = min(today, date(year, 12, 31))
    if end < start:
        raise ValueError("Cannot load a future year")
    prior_end = date(
        year - 1,
        end.month,
        28 if (end.month, end.day) == (2, 29) else end.day,
    )
    sessions = _sessions(client, end, classify=True)
    prior = _sessions(client, prior_end, classify=False)
    nights = fetch_sleep_summaries(client, start, end)
    wellness = client.get_daily_summaries(start, end)
    if not isinstance(wellness, dict) or not isinstance(
        wellness.get("data"), list
    ):
        raise ValueError("Unexpected daily summaries from Garmin")

    by_sport = {sport: [] for sport in SPORTS}
    by_day = defaultdict(list)
    weeks = Counter()
    months = {m: dict.fromkeys(SPORTS, 0.0) for m in range(1, end.month + 1)}
    month_time = Counter()
    longest = {}
    longest_session = None
    fastest = {}
    vo2 = []
    for session in sessions:
        day, sport = session.day, session.sport
        by_day[day].append(session)
        by_sport[sport].append(session)
        if session.seconds:
            weeks[day - timedelta(days=day.weekday())] += session.seconds
            months[day.month][sport] += session.seconds
            month_time[day.month] += session.seconds
            if (
                longest_session is None
                or session.seconds > longest_session.seconds
            ):
                longest_session = session
        if session.meters and sport in SPORTS[:3]:
            if sport not in longest or session.meters > longest[sport].meters:
                longest[sport] = session
        for label, seconds in session.splits.items():
            if label not in fastest or seconds < fastest[label].splits[label]:
                fastest[label] = session
        if session.vo2:
            vo2.append((day, session.vo2))

    distances = {}
    for sport in SPORTS[:3]:
        total = 0.0
        series = []
        for month in months:
            total += sum(
                s.meters or 0 for s in by_sport[sport] if s.day.month == month
            )
            series.append(total)
        distances[sport] = series
    weekdays = Counter(day.weekday() for day in by_day)
    return AnnualReport(
        current=_highlights(sessions, end),
        previous=_highlights(prior, prior_end),
        sports={key: _totals(group) for key, group in by_sport.items()},
        months=months,
        daily={
            day: _recorded(s.seconds for s in group)
            for day, group in by_day.items()
        },
        distances=distances,
        longest=longest,
        longest_session=longest_session,
        fastest=fastest,
        best_week=max(weeks.items(), key=lambda pair: pair[1], default=None),
        best_month=max(
            month_time.items(), key=lambda pair: pair[1], default=None
        ),
        weekday=max(weekdays.items(), key=lambda pair: pair[1], default=None),
        multi_sport_days=sum(
            len({s.sport for s in group}) > 1 for group in by_day.values()
        ),
        ascent=_recorded(s.ascent for s in sessions),
        vo2=vo2,
        sleep=_average(nights, end, "sleepTimeSeconds"),
        resting_hr=_average(
            wellness["data"], end, "heartRate", "restingValue"
        ),
        incomplete=any(
            s.seconds is None
            or s.kcal is None
            or (s.meters is None and s.sport in SPORTS[:3])
            for s in sessions + prior
        ),
    )
