"""Reproduce a monthly false positive, then show a real Sunday gap."""

import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
RANGE = ["--from", "2025-03-01", "--through", "2025-03-31"]


def run(args, expected_code):
    p = subprocess.run([sys.executable, "-m", "foldplan", *RANGE, "--format", "json", *args],
                       env={**os.environ, "PYTHONPATH": str(SRC)},
                       capture_output=True, text=True, check=False)
    if p.returncode != expected_code:
        sys.exit(f"Expected exit {expected_code}; got {p.returncode}: {p.stderr}")
    return json.loads(p.stdout)


def main():
    approximate = run(["--zone", "America/New_York", "--at", "02:30",
                       "--anomalies-only"], 1)
    exact = run(["--cronjob", str(HERE / "cronjob-monthly.json")], 0)
    sunday = run(["--cronjob", str(HERE / "cronjob-sunday.json"), "--anomalies-only"], 1)
    assert [x["local"] for x in approximate["occurrences"]] == ["2025-03-09T02:30"]
    assert exact["counts"] == {"unique": 1, "gap": 0, "fold": 0}
    assert [x["local"] for x in exact["occurrences"]] == ["2025-03-10T02:30"]
    assert [x["local"] for x in sunday["occurrences"]] == ["2025-03-09T02:30"]
    print("Daily approximation (not the job): March 9 02:30 is missing.")
    print("Actual monthly CronJob: only March 10 is selected; one UTC instant, exit 0.")
    print("Sunday CronJob really selects March 9: one gap, zero matching UTC instants, exit 1.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
