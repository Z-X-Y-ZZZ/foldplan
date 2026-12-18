"""Resolve local schedule labels by testing each UTC round trip."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone, tzinfo
import re
from typing import Callable, Iterable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

UTC = timezone.utc
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
MAX_DAYS = 3660
_NAME = re.compile(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*")


class AuditError(ValueError):
    """The requested schedule could not be evaluated."""


def _tz(name: str) -> tzinfo:
    if not isinstance(name, str) or not _NAME.fullmatch(name) or name.startswith(("posix/", "right/")):
        raise AuditError("use an IANA zone name such as America/New_York (or UTC)")
    if name.casefold() in {"local", "localtime", "posixrules"}:
        raise AuditError(f"{name!r} is a host-dependent time-zone alias; use an explicit IANA zone name")
    if name.casefold() == "factory":
        raise AuditError(f"{name!r} is a time-zone placeholder for unknown local time; use an explicit IANA zone name")
    if name == "UTC":
        return UTC
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise AuditError(
            f"time zone {name!r} not found; check the IANA name or install tzdata"
        ) from exc
    except (ValueError, OSError) as exc:
        raise AuditError(f"could not read time-zone data for {name!r}") from exc


def _occurrence(local: datetime, zone: tzinfo) -> dict:
    # Attaching tzinfo itself accepts even nonexistent wall times (PEP 495).
    # Test both folds, rejecting any UTC instant which maps to a different wall
    # clock reading. Deduplicate by UTC, not by same-zone datetime equality.
    candidates = {}
    for fold in (0, 1):
        utc = local.replace(tzinfo=zone, fold=fold).astimezone(UTC)
        mapped = utc.astimezone(zone)
        if mapped.replace(tzinfo=None) == local:
            candidates[utc] = mapped
    instants = [{"utc": utc.isoformat(timespec="seconds").replace("+00:00", "Z"),
                 "local_with_offset": candidates[utc].isoformat(timespec="seconds")}
                for utc in sorted(candidates)]
    return {
        "local": local.isoformat(timespec="minutes"),
        "status": ("gap", "unique", "fold")[len(instants)],
        "instants": instants,
    }


def audit(*, zone: str, start: date, end: date, at: time,
          days: Iterable[str] = DAYS, anomalies_only: bool = False) -> dict:
    """Evaluate an inclusive date range, selecting one local time per chosen day.

    The JSON-compatible report includes all counts even when occurrences are
    filtered. Uses the process's zoneinfo database; it does not run jobs or
    select a policy for skipped or repeated clock times.
    """
    if isinstance(days, str):
        raise AuditError("days must be a sequence of weekday abbreviations")
    selected = tuple(days)
    if (not selected or not all(isinstance(d, str) and d in DAYS for d in selected)
            or len(set(selected)) != len(selected)):
        raise AuditError("select one or more distinct weekdays: " + ", ".join(DAYS))
    selected_set = set(selected)
    return _evaluate(zone=zone, start=start, end=end, at=at,
                     selects=lambda day: DAYS[day.weekday()] in selected_set,
                     selection_metadata={"days": [d for d in DAYS if d in selected_set]},
                     anomalies_only=anomalies_only)


def _evaluate(*, zone: str, start: date, end: date, at: time,
              selects: Callable[[date], bool], selection_metadata: dict,
              anomalies_only: bool) -> dict:
    if type(start) is not date or type(end) is not date:
        raise AuditError("start and end must be calendar dates")
    span = (end - start).days + 1
    if not 1 <= span <= MAX_DAYS:
        raise AuditError(f"range must be inclusive, in order, and at most {MAX_DAYS} days")
    if (type(at) is not time or at.tzinfo is not None or
            at.second or at.microsecond or at.fold):
        raise AuditError("at must be a timezone-free HH:MM clock time")
    tz = _tz(zone)
    counts = {"unique": 0, "gap": 0, "fold": 0}
    occurrences = []
    try:
        for offset in range(span):
            day = start + timedelta(days=offset)
            if not selects(day):
                continue
            row = _occurrence(datetime.combine(day, at), tz)
            counts[row["status"]] += 1
            if not anomalies_only or row["status"] != "unique":
                occurrences.append(row)
    except (OverflowError, ValueError) as exc:
        raise AuditError("time could not be represented; check dates and time-zone data") from exc
    return {
        "format_version": 1, "zone": zone,
        "range": {"from": start.isoformat(), "through": end.isoformat()},
        "time": at.isoformat(timespec="minutes"),
        **selection_metadata,
        "anomalies_only": anomalies_only,
        "counts": counts, "occurrences": occurrences,
    }
