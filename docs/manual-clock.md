# Manual clock labels stop at 23:59

Foldplan audits a time **on the specified date**. Manual `--at` is an
ASCII, two-digit clock label from `00:00` through `23:59`; it is not an
ISO 8601 timestamp parser. If your intent is midnight at the start of
the next day, enter `00:00` and select that next date explicitly.

[Python 3.14 added ISO end-of-day support to
`time.fromisoformat`](https://github.com/python/cpython/blob/main/Misc/NEWS.d/3.14.0a1.rst).
The released RC2 delegated numeric range checking to that method. With
Python 3.14, `--at 24:00` therefore became `00:00` on the **same** selected
date. The [RC2 hosted test](https://github.com/Z-X-Y-ZZZ/foldplan/actions/runs/50250635524/job/154984885953#step:5:58)
caught this on macOS. The same tag also reproduced it on Linux with
CPython 3.14.11; CPython 3.12.16, on the same machine and same IANA data,
rejected it. RC3 constructs a clock time from the parsed numeric fields
instead. Normal time-zone and calendar rules are unchanged.

After installing into a virtual environment:

```sh
foldplan --zone Etc/UTC --from 2025-01-15 --through 2025-01-15 --at 24:00 --format json
foldplan --zone Etc/UTC --from 2025-01-15 --through 2025-01-15 --at 00:00 --format json
```

The first exits 2 with a diagnostic on stderr and empty stdout. The
second exits 0 with one occurrence at `2025-01-15T00:00:00Z` in the JSON report.
The upper legal boundary `23:59` likewise stays on January 15.
