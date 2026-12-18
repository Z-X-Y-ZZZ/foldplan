# Kubernetes CronJob support in 0.2.0rc2

This reads one Kubernetes `batch/v1` `CronJob` object serialized as
**UTF-8 JSON**. Kubernetes accepts JSON as well as YAML; Foldplan does
not parse YAML. Auditing is local and read-only. No cluster or API token
is needed, and the example manifests are not applied.

```sh
foldplan --cronjob examples/cronjob-monthly.json --from 2025-03-01 --through 2025-03-31
```

The complete, deployable-shape example contains `spec.jobTemplate`; it is
never executed. Use a manifest you already have in JSON, not an unrendered
Helm template. A rendered single JSON object is sufficient. Foldplan
does not validate the job template or the rest of Kubernetes' API schema.

## Supported profile: `kubernetes-cronjob-fixed-time-v1`

- Exactly five cron fields: **minute hour day-of-month month day-of-week**.
  The expression is at most 256 characters; fields use spaces or tabs.
- The first two fields are one ASCII numeric value each, 0–59 and 0–23,
  with one or two digits. A job has at most one nominal local minute on
  each selected date.
- Day-of-month (1–31), month (1–12), and day-of-week (0–6, Sunday is 0)
  each accept `*`, a numeric value, a comma-separated list, or a list
  containing ascending inclusive numeric ranges. Examples: `10`, `1,10,20`,
  `1-5`, and `1,15-20`. Overlapping list parts count each date once.
- Month always filters. If both day-of-month and day-of-week are restricted,
  **either** day rule can match, once. If one is `*`, the other selects dates.
  `1-31` is syntactically restricted, unlike `*`. Invalid calendar dates
  such as February 31 never match.
- `spec.timeZone` must be explicit and usable by Python's IANA zone database.
  The host pseudo-names `Local`, `localtime`, and `posixrules` and the
  tzdb placeholder `Factory` are rejected, irrespective of case. These
  restrictions also apply to manual `--zone`. Choose a business zone such
  as `America/New_York` or an explicit fixed zone such as `Etc/UTC`.
  See [the rationale and reproducible results](zone-boundaries.md).
  `spec.suspend` may be absent or `false`. True is rejected rather than
  reporting hypothetical runs for a suspended job.

The published [Kubernetes CronJob schema and schedule documentation](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/#writing-a-cronjob-spec)
covers a broader syntax. The day-field rule follows the usual standard-cron
[day-matching behavior](https://github.com/robfig/cron/blob/v3.0.1/spec.go).
This project only implements the profile above.

## What is rejected instead of guessed

- YAML, arrays, Kubernetes `List`, any different kind or API version, JSON
  duplicate keys, unsupported numeric constants, or files above 1 MiB.
- Missing `spec.timeZone`, a missing/malformed schedule, suspended jobs, or
  mixing `--cronjob` with `--zone`, `--at`, or `--on`.
- Wildcards, lists and ranges in the minute/hour fields; steps anywhere;
  symbolic months/weekdays; Sunday as 7; `?`, `L`, `W`, `#`; wraparound
  or descending ranges; mixing `*` with other terms in one field; signed
  or out-of-range values; seconds/year fields, descriptors such as
  `@monthly` or `@every`, embedded line breaks, and `TZ=`/`CRON_TZ=` prefixes.

Try the bundled `examples/cronjob-unsupported.json`: it uses `*/30` in
the minute field, which Kubernetes normally accepts but this fixed-time profile
rejects with exit 2 and a diagnostic about `spec.schedule minute`.

## Audit semantics, not controller predictions

Foldplan looks at **nominal local labels**. A gap shows that an explicitly
scheduled label has no UTC instant; a fold shows both candidate instants.
It does not say which instants a controller actually schedules or whether
a Job runs. Existing Jobs, deadlines, suspension history, controller
time-zone-data versions, concurrency policy, and recovery or missed-run
rules are outside the audit. Check the controller for execution policy.

Exit 0 means no gaps/folds for selected dates, including when none were
selected. For a deployment check that expects a run in the selected
range, check the sum of `counts` as well. Exit 1 indicates a gap or fold;
exit 2 indicates unsupported/invalid input. `--anomalies-only` changes
the rows printed, not the counts.

## A focused alternative to scheduling libraries

In a separate Linux test environment, [croniter 8.0.0](https://pypi.org/project/croniter/8.0.0/)
agreed with Foldplan's nominal date selection for eight test ranges. In
its timezone-aware mode it instead returned 03:00 for the 02:30 New York
spring gap, and it returned both offset versions for the 01:30 autumn
fold. That's useful iteration behavior, not an error. Foldplan exposes
the original missing label, the possible instants and a CI exit code
directly from a supported manifest. **Use croniter** if you want a
general expression iterator or broader cron syntax, not this limited
manifest audit.

See `examples/compare-croniter.py` and `examples/evidence/croniter-comparison.json`
for the exact inputs and observations. The comparison requires a separate
environment with `croniter==8.0.0`; neither the core tests nor the wheel
install require it. No behavior was measured against a live Kubernetes
controller. GitHub Actions was configured, not run in this audit.
