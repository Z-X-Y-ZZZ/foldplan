# Foldplan 0.2.0rc3 · private release candidate

RC2 accepted `--at 24:00` on Python 3.14 and then audited midnight on the
selected date. RC3 rejects that input with exit 2. `00:00` and `23:59`
still audit those labels on the specified date. This changes neither
CronJob JSON syntax nor time-zone resolution.

Run `python examples/cronjob-demo.py` directly from the source with Python
3.10+ and IANA time-zone data. For the CLI, install the extracted source in a
virtual environment with `python -m pip install .`. See [the parser
regression and how to reproduce it](docs/manual-clock.md).

This is a calendar audit, not an execution prediction. An exit 0 may
mean no date matched. Results depend on your time-zone database. This
candidate has not run on GitHub Actions and does not change RC2.
