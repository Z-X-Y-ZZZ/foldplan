"""Show one missing and one repeated New York job time, using historical dates."""

import os
from pathlib import Path
import subprocess
import sys

SRC = Path(__file__).resolve().parents[1] / "src"


if __name__ == "__main__":
    for start, end, clock in (("2025-03-08", "2025-03-10", "02:30"),
                              ("2025-11-01", "2025-11-03", "01:30")):
        p = subprocess.run(
            [sys.executable, "-m", "foldplan", "--zone", "America/New_York",
             "--from", start, "--through", end, "--at", clock, "--anomalies-only"],
            env={**os.environ, "PYTHONPATH": str(SRC)}, check=False,
        )
        if p.returncode != 1:
            sys.exit(f"Expected an anomalous schedule (exit 1); received exit {p.returncode}")
    print("Demo OK: one gap and one fold.")
