# Foldplan

**Audit fixed local-time schedules for missing or repeated wall-clock labels.**

> Pre-release. This is a calendar audit aid, not a deployment approval or a simulation of a Kubernetes controller.

New York clocks advanced past 02:30 on March 9, 2025. A rule for “every
day at 02:30 in New York” had no matching instant on that date:

```text
America/New_York at 02:30 | 2025-03-08 through 2025-03-10
unique=2 gap=1 fold=0
Showing gaps and folds only.
2025-03-09T02:30  GAP  no corresponding UTC instant
```

Foldplan reports which nominal local occurrences are unique, missing,
or repeated, with valid UTC instants where available. Read one Kubernetes
CronJob JSON manifest from a fixed-time subset, or enter a recurring local
time manually. Pass the configuration when you have one: a daily scan can
flag dates on which a monthly job is never scheduled.

[简体中文](docs/zh-CN.md) · [CronJob subset](docs/cronjob.md) · [JSON contract](docs/format.md) · [Release notes](RELEASE.md)

## Try it in a minute

From the extracted source checkout:

```sh
python examples/cronjob-demo.py
```

Requires Python 3.10+ and an IANA time-zone database. Most Linux and macOS
installations already provide one. On systems without one (often Windows),
install the [first-party tzdata package](https://docs.python.org/3/library/zoneinfo.html#data-sources)
in the same Python environment with `python -m pip install tzdata`. Foldplan
itself does not download time-zone data.

The demo compares a March 2025 daily approximation with the actual
monthly configuration: March 9 at 02:30 was missing in New York, but
the monthly job only selects March 10, whose 02:30 label is unambiguous.
That is not proof the scheduler will run the job. A second Sunday job
selects March 9 and reports a gap. `examples/demo.py` also demonstrates
the original manual mode and both UTC instants in an autumn fold.

## Audit a schedule

Install from this checkout in a virtual environment with
`python -m pip install .`. If needed, use `python -m pip install ".[tzdata]"`
to install the optional time-zone database too.

### Read the checked-in CronJob

```sh
foldplan --cronjob examples/cronjob-monthly.json \
  --from 2025-03-01 --through 2025-03-31 --format json
```

Requires one `batch/v1` CronJob in **JSON**, an explicit `spec.timeZone`,
and one fixed minute/hour with supported date selectors. It reads the
file locally and doesn't connect to a cluster. See [exact syntax and
rejections](docs/cronjob.md). Don't mix `--cronjob` with the manual flags.

### Manual recurrence

```sh
foldplan --zone America/New_York --from 2025-10-30 --through 2025-11-04 \
  --at 01:30 --anomalies-only --format json
```

Enter `--at` as two-digit `HH:MM` from `00:00` to `23:59`.
`24:00` is not a time label on the selected date.
Use `--on mon,tue,wed,thu,fri` to restrict the check to weekdays.
The date range is inclusive. Filtering only changes which rows are printed,
not the totals or exit status.

| Status | Meaning |
| --- | --- |
| 0 | Every selected occurrence has one instant, or no date matched the schedule in the interval |
| 1 | At least one occurrence is missing or repeated |
| 2 | Invalid schedule, unsupported time zone, or missing time-zone data |

Use `--format json` for automation around this **narrow calendar check**,
not as the only deployment gate. Check the count sum when at least one
matched date is expected: exit 0 with zero dates is not evidence for a run. To see how an ordinary job's UTC time changes across a transition,
omit `--anomalies-only`. A UTC offset change on its own does not exit 1.

### Python API

```python
from datetime import date, time
from foldplan import audit

result = audit(
    zone="Australia/Lord_Howe", at=time(1, 45),
    start=date(2025, 4, 5), end=date(2025, 4, 7),
)
print(result["counts"])
```

## What the report means

- **Unique:** exactly one UTC instant matched the wall time.
- **Gap:** zero; the local clock skipped past it.
- **Fold:** two; the local clock displayed the same time twice.

Foldplan does not run a task, validate an entire Kubernetes object, or imitate a scheduler's policy.
Some schedulers skip gaps, some delay the run, and their treatment of folds
can differ. Check your scheduler's policy. This tool shows which local
times need that decision, including half-hour transitions and full-day
calendar jumps. Calculations depend on the IANA time-zone data on your
system. For repeatable audits, record and pin the `tzdata` release, install it,
and set `PYTHONTZPATH` to the empty string so Python uses it instead of host
data. Match the controller’s data separately if you need to compare results.
The published checks were run on Linux, not on a real cluster or under hosted
CI. No Windows or macOS result is claimed.

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md)
