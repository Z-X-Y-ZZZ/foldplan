from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from foldplan import AuditError, audit_cronjob, load_cronjob


HERE = Path(__file__).resolve().parent.parent / "examples"


def config(schedule, zone="UTC", **spec):
    return {"apiVersion": "batch/v1", "kind": "CronJob",
            "metadata": {"name": "local-test"},
            "spec": {"schedule": schedule, "timeZone": zone, **spec}}


def scan(data, start="2025-03-01", end="2025-03-31", **more):
    return audit_cronjob(data, start=date.fromisoformat(start), end=date.fromisoformat(end), **more)


def labels(report):
    return [r["local"] for r in report["occurrences"]]


class ManifestTests(unittest.TestCase):
    def test_monthly_fixture_ignores_nonmatching_gap(self):
        r = scan(load_cronjob(HERE / "cronjob-monthly.json"))
        self.assertEqual(labels(r), ["2025-03-10T02:30"])
        self.assertEqual(r["counts"], {"unique": 1, "gap": 0, "fold": 0})
        self.assertEqual(r["occurrences"][0]["instants"][0]["utc"], "2025-03-10T06:30:00Z")
        self.assertEqual(r["schedule"], {
            "profile": "kubernetes-cronjob-fixed-time-v1", "expression": "30 2 10 * *",
            "name": "billing-export-monthly", "namespace": "finance",
        })
        self.assertNotIn("days", r)

    def test_real_sunday_gap_and_filter(self):
        r = scan(load_cronjob(HERE / "cronjob-sunday.json"), anomalies_only=True)
        self.assertEqual(labels(r), ["2025-03-09T02:30"])
        self.assertEqual(r["occurrences"][0]["instants"], [])
        self.assertEqual(r["counts"], {"unique": 4, "gap": 1, "fold": 0})

    def test_real_sunday_fold_reports_both_utc_instants(self):
        r = scan(config("30 1 * * 0", "America/New_York"), "2025-11-01", "2025-11-03")
        self.assertEqual([x["utc"] for x in r["occurrences"][0]["instants"]],
                         ["2025-11-02T05:30:00Z", "2025-11-02T06:30:00Z"])

    def test_restricted_dom_and_dow_or_with_no_duplicates(self):
        # March 9 is both Sunday and the ninth; March 16 is Sunday only;
        # March 10 is day-of-month only. Month becomes an additional AND.
        r = scan(config("00 09 9,10 3 0"), "2025-03-07", "2025-04-10")
        self.assertEqual(labels(r), ["2025-03-09T09:00", "2025-03-10T09:00", "2025-03-16T09:00",
                                     "2025-03-23T09:00", "2025-03-30T09:00"])

    def test_ranges_select_weekdays_and_months(self):
        r = scan(config("05 07 * 3-4 1-5"), "2025-03-07", "2025-03-10")
        self.assertEqual(labels(r), ["2025-03-07T07:05", "2025-03-10T07:05"])

    def test_nonexistent_calendar_day_and_leap_day(self):
        self.assertEqual(labels(scan(config("00 02 31 2 *"), "2025-02-01", "2025-02-28")), [])
        r = scan(config("00 02 29 2 *"), "2024-02-28", "2024-03-01")
        self.assertEqual(labels(r), ["2024-02-29T02:00"])

    def test_calendar_numeric_wildcard_is_not_an_explicit_full_range(self):
        r = scan(config("0 12 1-31 * 1"), "2025-03-03", "2025-03-04")
        self.assertEqual(len(labels(r)), 2)  # OR, both fields syntactically restricted.
        r = scan(config("0 12 * * 1"), "2025-03-03", "2025-03-04")
        self.assertEqual(len(labels(r)), 1)  # wildcard day filter, Mondays only.

    def test_negative_expression_cases(self):
        invalid = (
            "@monthly", "CRON_TZ=UTC 30 2 * * *", "TZ=UTC 30 2 * * *",
            "* 02 * * *", "30 2,3 * * *", "10-50 02 * * *", "30 24 * * *",
            "60 2 * * *", "30 2 ? * *", "30 2 L * *", "30 2 10W * *",
            "30 2 * JAN *", "30 2 * * SUN", "30 2 * * 5#2", "30 2 * * 7",
            "30 2 * * 5-1", "30 2 * * 1,,2", "30 2 * * *,1", "30 2 */2 * *",
            "30 2 * * * *", "30 2 * * *\n", "30 2 * * -1", "30 2 0 * *",
            "30 2 1 13 *", "30 2 +1 * *",
        )
        for expression in invalid:
            with self.subTest(expression=expression), self.assertRaisesRegex(AuditError, "spec.schedule"):
                scan(config(expression))

    def test_manifest_rejections_are_explicit(self):
        for manifest in ({"kind": "List"}, {"kind": "CronJob", "apiVersion": "batch/v1beta1"},
                         config("30 2 * * 0", zone=None), config("30 2 * * 0", suspend=True),
                         config("30 2 * * 0", suspend="false")):
            with self.subTest(manifest=manifest), self.assertRaises(AuditError):
                scan(manifest)

    def test_host_pseudo_names_are_not_explicit_cronjob_zones(self):
        for zone in ("Local", "localtime", "POSIXRULES"):
            with self.subTest(zone=zone), self.assertRaisesRegex(AuditError, "host-dependent.*IANA"):
                scan(config("30 2 * * 0", zone=zone))
        with self.assertRaisesRegex(AuditError, "placeholder.*IANA"):
            scan(config("30 2 * * 0", zone="Factory"))
        self.assertEqual(scan(config("30 2 9 3 *", zone="Etc/UTC"))["counts"]["gap"], 0)
        self.assertEqual(scan(config("30 2 9 3 *", zone="Etc/GMT+5"))["occurrences"][0]["instants"][0]["utc"],
                         "2025-03-09T07:30:00Z")

    def test_file_loader_rejects_bad_json_duplicates_and_large_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "job.json"
            for data in (b'{"kind":"CronJob","kind":"Other"}', b'{"number":Infinity}',
                         b'kind: CronJob\n', b'[{"kind":"CronJob"}]', b'\xff',
                         b"x" * (1024 * 1024 + 1)):
                with self.subTest(prefix=data[:30]):
                    path.write_bytes(data)
                    with self.assertRaises(AuditError):
                        load_cronjob(path)
            path.write_text(json.dumps(config("30 2 10 * *")), encoding="utf-8-sig")
            self.assertEqual(load_cronjob(path)["kind"], "CronJob")


class ManifestCLITests(unittest.TestCase):
    def run_manifest(self, file, *args):
        return subprocess.run([sys.executable, "-m", "foldplan", "--from", "2025-03-01", "--through",
                               "2025-03-31", "--cronjob", str(file), "--format", "json", *args],
                              capture_output=True, text=True)

    def test_fixed_false_positive_and_actual_gap_status(self):
        monthly = self.run_manifest(HERE / "cronjob-monthly.json")
        sunday = self.run_manifest(HERE / "cronjob-sunday.json")
        self.assertEqual(monthly.returncode, 0, monthly.stderr)
        self.assertEqual(sunday.returncode, 1, sunday.stderr)
        self.assertEqual(json.loads(monthly.stdout)["counts"]["gap"], 0)
        self.assertEqual(json.loads(sunday.stdout)["counts"]["gap"], 1)

    def test_modes_are_exclusive_and_errors_go_to_stderr(self):
        for opt, value in (("--on", "sun"), ("--zone", "UTC"), ("--at", "01:30")):
            with self.subTest(opt=opt):
                err = self.run_manifest(HERE / "cronjob-monthly.json", opt, value)
                self.assertEqual(err.returncode, 2)
                self.assertEqual(err.stdout, "")
                self.assertIn("cannot be combined", err.stderr)
        missing = self.run_manifest(HERE / "nonexistent.json")
        self.assertEqual(missing.returncode, 2)
        self.assertEqual(missing.stdout, "")
        self.assertIn("regular file", missing.stderr)


if __name__ == "__main__":
    unittest.main()
