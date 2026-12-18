# Explicit zone names: paired review of Foldplan RC1 and RC2

`PYTHONTZPATH` controls where Python reads TZif files. Some installations
expose `localtime` as a name whose file points to the host's system time
zone. In RC1, a manifest with `timeZone: "localtime"` and `30 2 9 3 *`
could return exit 0 with a unique March 9, 2025 local label on a UTC
fixture, or exit 1 with a gap on a New York fixture. The JSON manifest is
identical; only the host alias file changes. `Local` and `posixrules` had
the same issue when the supplied database exposed those names. Explicit
`America/New_York` stayed exit 1 and `Etc/UTC` stayed exit 0 in both fixtures.

The peer reviewer challenged the initial host-only repair with `Factory`.
This is an actual tzdb entry: the default abbreviation `-00` signals an
unknown time zone, and distributors may change the data. RC1 flattened
that distinction into a unique UTC result. RC2 treats it separately as an
unknown-zone placeholder and exits 2 rather than reporting a clean audit.
That choice is Foldplan's scope, not a claim that all Kubernetes servers
reject it. Kubernetes's validator explicitly rejects `Local`; server
lookup also depends on its own time-zone data.

The guard does not require slashes, insist on a canonical spelling, or
try to validate the provenance of every local tzdb entry. Real explicit
fixed offsets such as `Etc/GMT+5` remain usable. The tested changes do not
alter the supported cron expression profile, JSON schema, or historical
label mapping. Use a matching IANA database for meaningful comparisons.

## Review and verification

Both reviewers executed the original wheel independently. The peer's OR
calendar tests covered a date matching only day-of-month, one matching
only weekday on a DST gap, one meeting both conditions counted once, a
month filter, explicit full ranges versus wildcards, plus Lord Howe's
30-minute gap and fold. Those cases passed. Our disagreement was about
including the valid-but-unknown `Factory` entry, resolved by checking
upstream tzdb semantics and the actual CLI output. The evaluator still
does not predict controller execution or validate a full CronJob schema.

Use a Linux Python environment with IANA files for `Etc/UTC`,
`America/New_York`, `Etc/GMT+5`, and `Factory`. Install the desired wheel
locally, then run this from the source archive:

```sh
python3 examples/verify-host-zones.py /path/to/venv/bin/foldplan fixed
```

Use `original` with RC1 to reproduce the original behavior; the `Factory`
positive baseline expects the upstream zero-offset placeholder, as in our
tzdb 2026c. The script creates isolated temporary lookups and does not
change the system database. No manifest is applied. The source includes
these replay scripts and synthetic examples; older private run logs are not
distributed. The tests also assert both error diagnostics.

Sources: [Kubernetes CronJob time zones](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/#time-zones), [Kubernetes zone validator](https://github.com/kubernetes/kubernetes/blob/master/pkg/apis/batch/validation/validation.go), [tzdb Factory](https://github.com/eggert/tz/blob/main/factory), [Python 3.12 zoneinfo](https://docs.python.org/3.12/library/zoneinfo.html).

## Independent candidate replay

The peer installed the final RC2 wheel independently and checked both CLI
modes. It passed all 46 rows in the peer matrix; RC1 passed 12 of those
same rows. Those rows include overlapping coverage with the fixtures
above, mixed-case pseudo-names, `Factory`, and valid alternatives
`Asia/Chongqing`, `Etc/Universal`, and `Etc/GMT+4`. With a separately
available Python tzdata 2026.6 package, the peer also checked a real
`CET` gap. The previously successful nine calendar/rejection rows were
unchanged, and the three `localtime` reproductions switched to a clear
exit 2. The results are not distinct bug counts.

```sh
python3 examples/peer-gate.py /path/to/venv/bin/foldplan examples/cronjob-monthly.json fresh-peer-output
```

System-specific rows and the optional CET check depend on the databases
available. Tests were executed on Linux with an installed wheel and a separate
Python environment. No Windows, macOS, real deployment or hosted CI run
was verified.
