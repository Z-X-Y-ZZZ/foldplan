"""Optional comparison, not part of the Foldplan runtime.

Run in a separate venv containing croniter==8.0.0. Use naive iteration
to check date selection independently; aware iteration demonstrates
a different question, namely the instants chosen by that library.
"""

from datetime import date, datetime, time, timedelta
import importlib.metadata as md
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from croniter import croniter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from foldplan import audit_cronjob


def job(expression, zone="UTC"):
    return {"apiVersion": "batch/v1", "kind": "CronJob",
            "spec": {"schedule": expression, "timeZone": zone}}


def dates(expression, start, end):
    base = datetime.combine(start, time()) - timedelta(seconds=1)
    itr = croniter(expression, base)
    output = []
    while (stamp := itr.get_next(datetime)).date() <= end:
        output.append(stamp.isoformat(timespec="minutes"))
    return output


def main():
    cases = [
        ("30 2 10 * *", "2025-02-01", "2025-04-30"),
        ("15 3 * * 1-5", "2025-01-01", "2025-04-30"),
        ("00 23 9,10 3 0", "2025-02-23", "2025-04-06"),
        ("05 07 2,15-17 1,3-4 *", "2025-01-01", "2025-05-01"),
        ("30 2 29 2 *", "2024-02-01", "2024-03-01"),
        ("30 2 * * 0", "2025-03-01", "2025-03-31"),
        ("30 1 * * 0", "2025-11-01", "2025-11-30"),
        ("0 0 1-31 * 1", "2025-03-03", "2025-03-09"),
    ]
    evidence = []
    for expr, lo, hi in cases:
        begin, end = date.fromisoformat(lo), date.fromisoformat(hi)
        ours = [r["local"] for r in audit_cronjob(job(expr), start=begin, end=end)["occurrences"]]
        theirs = dates(expr, begin, end)
        assert ours == theirs, expr
        evidence.append({"expression": expr, "from": lo, "through": hi, "matched_labels": len(ours)})
    aware = []
    for expr, day in (("30 2 * * 0", (2025, 3, 8)), ("30 1 * * 0", (2025, 11, 1))):
        zone = "America/New_York"
        initial = datetime(*day, tzinfo=ZoneInfo(zone))
        itr = croniter(expr, initial)
        aware_times = [itr.get_next(datetime).isoformat() for _ in range(3)]
        ours = audit_cronjob(job(expr, zone), start=initial.date(),
                            end=initial.date()+timedelta(days=1))["occurrences"]
        aware.append({"expression": expr, "croniter_next_aware": aware_times,
                      "foldplan_nominal_label_and_candidates": ours})
    print(json.dumps({"croniter": md.version("croniter"), "date_cross_checks": evidence,
                      "different_aware_policy_results": aware}, indent=2))


if __name__ == "__main__":
    main()
