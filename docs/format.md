# Version 1 JSON contract

The CLI writes one JSON object to stdout for an evaluated schedule (exit 0
or 1). Invalid input is exit 2 with diagnostics on stderr and no JSON.
The Python API returns the same object shape, or raises `AuditError`.

For a New York fall-back audit of October 30 through November 4, 2025,
at 01:30 with `--anomalies-only`:

```json
{
  "format_version": 1,
  "zone": "America/New_York",
  "range": {"from": "2025-10-30", "through": "2025-11-04"},
  "time": "01:30",
  "days": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
  "anomalies_only": true,
  "counts": {"unique": 5, "gap": 0, "fold": 1},
  "occurrences": [
    {
      "local": "2025-11-02T01:30",
      "status": "fold",
      "instants": [
        {"utc": "2025-11-02T05:30:00Z", "local_with_offset": "2025-11-02T01:30:00-04:00"},
        {"utc": "2025-11-02T06:30:00Z", "local_with_offset": "2025-11-02T01:30:00-05:00"}
      ]
    }
  ]
}
```

Inspect the fields, not the order of JSON object keys. Weekdays start on
Monday; occurrences are sorted by local date, each occurrence's candidates
by UTC. The count sum equals the number of selected dates, including when
the list is filtered. The scan is bounded to 3,660 inclusive calendar days.

Inputs use exact ISO dates and minute precision. The labels in `local`
have no UTC offset; candidate timestamps have seconds and an explicit
offset or `Z`. Historical offsets may themselves include seconds.
The optional context of what your scheduler did is outside the format.
No timestamps from the run itself are included. For reproducibility,
run against identical time-zone data.

## CronJob reports

CronJob mode retains `zone`, `range`, `time`, `counts`, `occurrences`,
`anomalies_only`, and `format_version: 1`. Instead of a `days` field, it
contains a `schedule` object. This keeps the weekly manual format intact:

```json
{
  "profile": "kubernetes-cronjob-fixed-time-v1",
  "expression": "30 2 10 * *",
  "name": "billing-export-monthly",
  "namespace": "finance"
}
```

The expression uses normalized spaces. Name and namespace are `null`
when not given. The records come only from dates selected by the named
manifest. Counts are of nominal labels and never of running Jobs.
[Exact supported syntax and controller limits](cronjob.md).

## Why two round trips?

[PEP 495](https://peps.python.org/pep-0495/) allows construction of a
missing wall time without raising an error. Foldplan tries the two
possible fold values, converts each to UTC, and converts the UTC instant
back to the explicit zone. The check keeps only round trips preserving
the original local label, deduplicated by UTC. The tests check that result
against a minute-by-minute inverse search for representative modern cases.
