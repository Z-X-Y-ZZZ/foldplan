"""Console and machine-readable output for local-time audits."""

import argparse
from datetime import date, time
import json
import re

from . import AuditError, __version__, audit, audit_cronjob, load_cronjob
from .core import DAYS


def _date(raw):
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
            return date.fromisoformat(raw)
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected a valid YYYY-MM-DD date")


def _time(raw):
    try:
        if re.fullmatch(r"[0-9]{2}:[0-9]{2}", raw):
            hour, minute = map(int, raw.split(":"))
            return time(hour, minute)
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected a valid 24-hour HH:MM time")


def _text(result):
    r = result["range"]
    print(f'{result["zone"]} at {result["time"]} | {r["from"]} through {r["through"]}')
    if "schedule" in result:
        source = result["schedule"]
        identity = "/".join(part for part in (source["namespace"], source["name"]) if part)
        print(f'CronJob{(" " + identity) if identity else ""}: {source["expression"]}')
    print(" ".join(f"{kind}={count}" for kind, count in result["counts"].items()))
    if result["anomalies_only"]:
        print("Showing gaps and folds only.")
    for row in result["occurrences"]:
        options = ", ".join(
            f'{i["utc"]} ({i["local_with_offset"]})' for i in row["instants"]
        ) or "no corresponding UTC instant"
        print(f'{row["local"]}  {row["status"].upper()}  {options}')


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="foldplan", description="Audit a recurring local time for missing or repeated occurrences.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument("--zone", metavar="IANA_ZONE")
    p.add_argument("--cronjob", metavar="JSON_FILE", help="audit one Kubernetes CronJob JSON file")
    p.add_argument("--from", dest="start", type=_date, required=True, metavar="YYYY-MM-DD")
    p.add_argument("--through", dest="end", type=_date, required=True, metavar="YYYY-MM-DD")
    p.add_argument("--at", type=_time, metavar="HH:MM")
    p.add_argument("--on", metavar="DAYS",
                   help="comma-separated weekdays: mon,tue,wed,thu,fri,sat,sun (default all)")
    p.add_argument("--anomalies-only", action="store_true", help="omit unique occurrences but still count them")
    p.add_argument("--format", choices=("text", "json"), default="text")
    args = p.parse_args(argv)
    try:
        common = dict(start=args.start, end=args.end, anomalies_only=args.anomalies_only)
        if args.cronjob is not None:
            if args.zone is not None or args.at is not None or args.on is not None:
                p.error("--cronjob cannot be combined with --zone, --at, or --on")
            r = audit_cronjob(load_cronjob(args.cronjob), **common)
        else:
            if args.zone is None or args.at is None:
                p.error("supply --cronjob, or both --zone and --at")
            days = DAYS if args.on is None else [s.strip().lower() for s in args.on.split(",")]
            r = audit(zone=args.zone, at=args.at, days=days, **common)
    except AuditError as exc:
        p.error(str(exc))
    if args.format == "json":
        print(json.dumps(r, ensure_ascii=True, sort_keys=True, separators=(",", ":")))
    else:
        _text(r)
    return int(bool(r["counts"]["gap"] or r["counts"]["fold"]))
