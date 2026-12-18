import json
import os
import subprocess
import sys
import unittest
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from foldplan import AuditError, audit


def single(day, at, zone="America/New_York"):
    return audit(zone=zone, start=date.fromisoformat(day), end=date.fromisoformat(day),
                 at=time.fromisoformat(at))["occurrences"][0]


class AuditTests(unittest.TestCase):
    def test_spring_gap(self):
        r = single("2025-03-09", "02:30")
        self.assertEqual(r["status"], "gap")
        self.assertEqual(r["instants"], [])

    def test_fall_fold(self):
        r = single("2025-11-02", "01:30")
        self.assertEqual(r["status"], "fold")
        self.assertEqual(r["instants"], [
            {"utc": "2025-11-02T05:30:00Z", "local_with_offset": "2025-11-02T01:30:00-04:00"},
            {"utc": "2025-11-02T06:30:00Z", "local_with_offset": "2025-11-02T01:30:00-05:00"},
        ])

    def test_gap_boundary_is_not_inclusive_at_end(self):
        self.assertEqual(single("2025-03-09", "01:59")["status"], "unique")
        self.assertEqual(single("2025-03-09", "02:59")["status"], "gap")
        self.assertEqual(single("2025-03-09", "03:00")["status"], "unique")

    def test_fold_boundary_is_not_inclusive_at_end(self):
        self.assertEqual(single("2025-11-02", "00:59")["status"], "unique")
        self.assertEqual(single("2025-11-02", "01:00")["status"], "fold")
        self.assertEqual(single("2025-11-02", "02:00")["status"], "unique")

    def test_half_hour_fold(self):
        r = single("2025-04-06", "01:45", "Australia/Lord_Howe")
        self.assertEqual([x["utc"] for x in r["instants"]],
                         ["2025-04-05T14:45:00Z", "2025-04-05T15:15:00Z"])

    def test_half_hour_gap(self):
        self.assertEqual(single("2025-10-05", "02:15", "Australia/Lord_Howe")["status"], "gap")
        self.assertEqual(single("2025-10-05", "02:30", "Australia/Lord_Howe")["status"], "unique")

    def test_full_day_skip(self):
        self.assertEqual(single("2011-12-30", "12:00", "Pacific/Apia")["status"], "gap")

    def test_fractional_offset(self):
        r = single("2025-07-01", "03:00", "Asia/Kathmandu")
        self.assertEqual([x["utc"] for x in r["instants"]], ["2025-06-30T21:15:00Z"])

    def test_unique_deduplicates_folds(self):
        r = single("2025-11-02", "01:30", "UTC")
        self.assertEqual(r["status"], "unique")
        self.assertEqual(len(r["instants"]), 1)

    def test_selection_and_complete_counts(self):
        kwargs = dict(zone="America/New_York", start=date(2025, 3, 8), end=date(2025, 3, 10),
                      at=time(2, 30))
        r = audit(**kwargs, days=("sun", "sat"), anomalies_only=True)
        self.assertEqual(r["days"], ["sat", "sun"])
        self.assertEqual(r["counts"], {"unique": 1, "gap": 1, "fold": 0})
        self.assertEqual([row["local"] for row in r["occurrences"]], ["2025-03-09T02:30"])
        self.assertEqual(audit(**kwargs, days=["thu"])["occurrences"], [])

    def test_rejects_invalid_parameters(self):
        base = dict(zone="UTC", start=date(2025, 1, 1), end=date(2025, 1, 2), at=time(2, 30))
        for changes in ({"days": []}, {"days": ["fri", "fri"]}, {"days": "fri"},
                        {"at": time(2, 30, 1)}, {"at": time(1, tzinfo=timezone.utc)},
                        {"at": time(2, fold=1)}, {"end": date(2024, 9, 1)},
                        {"end": date(2040, 1, 1)}, {"zone": "../UTC"},
                        {"zone": "/etc/passwd"}, {"zone": "right/UTC"},
                        {"zone": "Not_A_Zone/Not_A_City"}):
            with self.subTest(changes=changes), self.assertRaises(AuditError):
                audit(**(base | changes))

    def test_date_boundary_overflow(self):
        with self.assertRaisesRegex(AuditError, "represented"):
            single("0001-01-01", "00:00", "Etc/GMT-14")

    def test_roundtrip_checked_against_utc_minute_search(self):
        # Independent inverse across half-hour and standard transitions.
        for zone, ymd, at in (
            ("America/New_York", "2025-11-02", "01:30"),
            ("Australia/Lord_Howe", "2025-10-05", "02:15"),
            ("Pacific/Apia", "2011-12-30", "12:00"),
            ("Asia/Kathmandu", "2025-07-01", "03:00"),
        ):
            with self.subTest(zone=zone, ymd=ymd, at=at):
                loc = datetime.fromisoformat(ymd + "T" + at)
                utc = loc.replace(tzinfo=timezone.utc)
                tz = ZoneInfo(zone)
                expected = []
                for delta in range(-1440, 1441):
                    candidate = utc + timedelta(minutes=delta)
                    if candidate.astimezone(tz).replace(tzinfo=None) == loc:
                        expected.append(candidate.isoformat().replace("+00:00", "Z"))
                self.assertEqual([r["utc"] for r in single(ymd, at, zone)["instants"]], expected)


class CLITests(unittest.TestCase):
    def runcli(self, *flags, env=None):
        base = "--zone America/New_York --from 2025-11-02 --through 2025-11-02 --at 01:30".split()
        return subprocess.run([sys.executable, "-m", "foldplan", *base, *flags],
                              capture_output=True, text=True, check=False, env=env)

    def test_json_and_ambiguous_exit(self):
        r = self.runcli("--format", "json")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr, "")
        self.assertEqual(json.loads(r.stdout)["counts"], {"unique": 0, "gap": 0, "fold": 1})

    def test_equal_exit_and_empty_weekdays(self):
        self.assertEqual(self.runcli("--zone", "UTC").returncode, 0)
        self.assertEqual(self.runcli("--on", "mon").returncode, 0)

    def test_errors_are_stderr_2(self):
        for flag, val in (("--from", "2025-02-29"), ("--at", "24:00"), ("--at", "08:00:00"),
                          ("--on", "tue,"), ("--zone", "No/Such_Zone")):
            with self.subTest(flag=flag, val=val):
                r = self.runcli(flag, val)
                self.assertEqual(r.returncode, 2)
                self.assertEqual(r.stdout, "")
                self.assertIn("error:", r.stderr)

    def test_manual_clock_accepts_both_ends_of_a_date(self):
        for at in ("00:00", "23:59"):
            with self.subTest(at=at):
                r = self.runcli("--zone", "Etc/UTC", "--at", at, "--format", "json")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(r.stderr, "")
                data = json.loads(r.stdout)
                self.assertEqual(data["time"], at)
                self.assertEqual(data["occurrences"][0]["local"], f"2025-11-02T{at}")
                self.assertEqual(data["occurrences"][0]["instants"][0]["utc"],
                                 f"2025-11-02T{at}:00Z")

    def test_manual_clock_rejects_out_of_range_and_noncanonical_forms(self):
        for at in ("24:00", "24:01", "23:60", "0:00", "00:00:00", "00:00Z", "００:００"):
            with self.subTest(at=at):
                r = self.runcli("--zone", "Etc/UTC", "--at", at, "--format", "json")
                self.assertEqual(r.returncode, 2, (r.stdout, r.stderr))
                self.assertEqual(r.stdout, "")
                self.assertIn("expected a valid 24-hour HH:MM time", r.stderr)

    def test_host_pseudo_names_fail_closed_in_manual_mode(self):
        for name in ("LOCAL", "localtime", "posixrules"):
            with self.subTest(zone=name):
                r = self.runcli("--zone", name, "--format", "json")
                self.assertEqual(r.returncode, 2)
                self.assertEqual(r.stdout, "")
                self.assertIn("host-dependent time-zone alias", r.stderr)

    def test_factory_is_a_placeholder_not_a_business_timezone(self):
        r = self.runcli("--zone", "Factory", "--format", "json")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, "")
        self.assertIn("placeholder for unknown local time", r.stderr)

    def test_system_local_tz_does_not_change_explicit_zone(self):
        flags = ("--format", "json")
        left = self.runcli(*flags, env={**os.environ, "TZ": "Pacific/Honolulu"})
        right = self.runcli(*flags, env={**os.environ, "TZ": "Asia/Kathmandu"})
        self.assertEqual(left.returncode, 1)
        self.assertEqual(left.stdout, right.stdout)


if __name__ == "__main__":
    unittest.main()
