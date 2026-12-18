# Changelog

## 0.2.0rc3

- Keep manual `--at` within 00:00–23:59, independent of Python's ISO time
  parser. On Python 3.14, RC2 could silently interpret `24:00` as midnight
  on the requested date. RC3 rejects it with exit 2. No CronJob rule,
  time-zone mapping, report field or exit-code meaning changed.

## 0.2.0rc2

- Reject known host pseudo-names and the unknown-zone Factory placeholder
  in both CLI modes and the library. The calendar rules and reports are
  unchanged; published tzdb version differences still apply.

## 0.2.0rc1

- Read a Kubernetes batch/v1 CronJob JSON manifest with one fixed daily
  minute and documented calendar selectors.
- Require an explicit zone and reject unsupported expressions or suspended
  jobs instead of treating them as a daily approximation.
- Keep manual mode compatible; add a schedule source object to JSON in
  manifest mode and include the monthly false-positive regression.

## 0.1.0

- Audit daily or weekday-selected local schedules over a date range.
- Detect gaps and folds and emit JSON/text with distinct exit statuses.
