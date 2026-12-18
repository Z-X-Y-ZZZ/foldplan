# Foldplan 0.2.0rc2 · limited pre-release

This is the same fixed-time CronJob JSON audit as RC1, except that known
host aliases `Local`, `localtime`, and `posixrules`, and the unknown-zone
placeholder `Factory`, now fail explicitly (exit 2). A seemingly clean
result must come from an explicit business time zone, not a host default
or placeholder. No schema or schedule/date rule changed.

Run `python examples/cronjob-demo.py` for the monthly-versus-Sunday gap
example. See [explicit-zone evidence](docs/zone-boundaries.md) for installed
wheel reproduction and the independent calendar/half-hour checks.
Requires Python 3.10+ with IANA time-zone data. This release includes source,
not a prebuilt wheel. Run `python examples/cronjob-demo.py` from the extracted
source without installing. To install the CLI, run `python -m pip install .`
from that directory in a virtual environment. The install requires the
build tools listed in `pyproject.toml`; the demo does not. If your system lacks
IANA data, install `tzdata` in the Python environment before running the demo.

This is an opt-in pre-release for audits of nominal local labels, not a
Kubernetes controller prediction, standalone deployment gate, or broad cron
validator. Exit 0 can mean no dates matched; check the count sum separately.
Results depend on the IANA data in use. Verified locally on Linux; no Windows,
macOS, Kubernetes-cluster or hosted CI result is claimed.
