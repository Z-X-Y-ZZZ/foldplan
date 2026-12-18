# Contributing

For a comparison bug, include the UTC instants you expect, the named time
zone, the exact local date and time, and the zone-data source. Prefer small
historical counterexamples; future offset rules can change.

Run `python -m pip install -e ".[tzdata]"` and then
`python -m unittest discover -s tests -v`. A change affecting JSON shape,
date bounds, or exit codes should update the format contract. Keep the
base package dependency-free and don't make it execute scheduled commands.
