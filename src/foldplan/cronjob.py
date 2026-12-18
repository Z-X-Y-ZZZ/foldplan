"""Audit the nominal wall-clock labels of one Kubernetes CronJob JSON manifest."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time
from pathlib import Path
import json
import re

from .core import AuditError, _evaluate

_SIZE_CAP = 1024 * 1024
_INT = re.compile(r"[0-9]{1,2}")
_PART = re.compile(r"([0-9]{1,2})(?:-([0-9]{1,2}))?")
_RECORD_NAME = re.compile(r"[a-z0-9](?:[-a-z0-9.]*[a-z0-9])?")


@dataclass(frozen=True)
class _Schedule:
    expression: str
    clock: time
    dom: frozenset[int] | None
    month: frozenset[int] | None
    dow: frozenset[int] | None

    def matches(self, day: date) -> bool:
        if self.month is not None and day.month not in self.month:
            return False
        dom_matches = self.dom is None or day.day in self.dom
        # Kubernetes uses Sunday=0; datetime.weekday() starts at Monday.
        dow_matches = self.dow is None or (day.weekday() + 1) % 7 in self.dow
        if self.dom is not None and self.dow is not None:
            return dom_matches or dow_matches
        return dom_matches and dow_matches


def _clock(field: str, hi: int, label: str) -> int:
    if not _INT.fullmatch(field) or int(field) > hi:
        raise AuditError(f"spec.schedule {label}: expected one numeric value from 0 to {hi}")
    return int(field)


def _selector(field: str, lo: int, hi: int, label: str) -> frozenset[int] | None:
    if field == "*":
        return None
    values: set[int] = set()
    for item in field.split(","):
        match = _PART.fullmatch(item)
        if not match:
            raise AuditError(f"spec.schedule {label}: use *, numeric lists, or ascending numeric ranges")
        first, last = match.groups()
        start, end = int(first), int(last if last is not None else first)
        if not lo <= start <= end <= hi:
            raise AuditError(f"spec.schedule {label}: values/ranges must be ascending within {lo}–{hi}")
        values.update(range(start, end + 1))
    return frozenset(values)


def _parse_expression(expression: str) -> _Schedule:
    if (not isinstance(expression, str) or len(expression) > 256 or
            any(c.isspace() and c not in " \t" for c in expression)):
        raise AuditError("spec.schedule: expected one five-field cron expression on one line")
    fields = expression.split()
    if len(fields) != 5:
        raise AuditError("spec.schedule: expected five fields (minute hour day-of-month month day-of-week)")
    minute, hour, dom, month, dow = fields
    return _Schedule(
        " ".join(fields), time(_clock(hour, 23, "hour"), _clock(minute, 59, "minute")),
        _selector(dom, 1, 31, "day-of-month"),
        _selector(month, 1, 12, "month"),
        _selector(dow, 0, 6, "day-of-week"),
    )


def _deduplicate(pairs):
    obj = {}
    for key, val in pairs:
        if key in obj:
            raise AuditError("CronJob JSON contains a duplicate object key")
        obj[key] = val
    return obj


def _bad_number(_):
    raise AuditError("CronJob JSON contains a nonstandard numeric constant")


def load_cronjob(path: str | Path) -> dict:
    """Load one UTF-8 Kubernetes object, not a YAML document or a List."""
    try:
        path = Path(path)
        if not path.is_file():
            raise AuditError("CronJob JSON input must be a regular file")
        with path.open("rb") as src:
            raw = src.read(_SIZE_CAP + 1)
    except OSError as exc:
        raise AuditError("could not read the CronJob JSON file") from exc
    if len(raw) > _SIZE_CAP:
        raise AuditError("CronJob JSON exceeds the 1 MiB input limit")
    try:
        obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_deduplicate,
                         parse_constant=_bad_number)
    except json.JSONDecodeError as exc:
        raise AuditError(f"CronJob input is not valid JSON (line {exc.lineno}, column {exc.colno})") from None
    except (UnicodeError, RecursionError) as exc:
        raise AuditError("CronJob JSON must be UTF-8 with bounded nesting") from exc
    except ValueError as exc:
        if isinstance(exc, AuditError):
            raise
        raise AuditError("CronJob JSON contains an unsupported numeric value") from exc
    if not isinstance(obj, dict):
        raise AuditError("expected one Kubernetes CronJob object, not a list")
    return obj


def _metadata_name(metadata: dict, key: str) -> str | None:
    value = metadata.get(key)
    if key in metadata and (not isinstance(value, str) or len(value) > 253 or not _RECORD_NAME.fullmatch(value)):
        raise AuditError(f"metadata.{key}: expected a printable Kubernetes-style name")
    return value


def audit_cronjob(manifest: dict, *, start: date, end: date, anomalies_only: bool = False) -> dict:
    """Audit calendar matches in an active, explicitly zoned batch/v1 CronJob.

    The result enumerates nominal labels even if a controller would skip or
    adjust an occurrence. It does not validate the rest of the Kubernetes spec.
    """
    if (not isinstance(manifest, dict) or manifest.get("apiVersion") != "batch/v1"
            or manifest.get("kind") != "CronJob"):
        raise AuditError("expected one Kubernetes batch/v1 CronJob object (not a List or a different kind)")
    spec = manifest.get("spec")
    if not isinstance(spec, dict):
        raise AuditError("CronJob spec must be an object")
    zone = spec.get("timeZone")
    if not isinstance(zone, str) or not zone:
        raise AuditError("spec.timeZone is required; an implicit controller time zone is not audited")
    suspend = spec.get("suspend", False)
    if type(suspend) is not bool:
        raise AuditError("spec.suspend must be a boolean")
    if suspend:
        raise AuditError("spec.suspend is true; suspended CronJobs are not audited")
    metadata = manifest.get("metadata", {})
    if not isinstance(metadata, dict):
        raise AuditError("metadata must be an object")
    schedule = _parse_expression(spec.get("schedule"))
    source = {
        "profile": "kubernetes-cronjob-fixed-time-v1",
        "expression": schedule.expression,
        "name": _metadata_name(metadata, "name"),
        "namespace": _metadata_name(metadata, "namespace"),
    }
    return _evaluate(zone=zone, start=start, end=end, at=schedule.clock, selects=schedule.matches,
                     selection_metadata={"schedule": source}, anomalies_only=anomalies_only)
