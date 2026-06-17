# Transaction Velocity Checker

[![tests](https://github.com/ayondey47/transaction-velocity-checker/actions/workflows/tests.yml/badge.svg)](https://github.com/ayondey47/transaction-velocity-checker/actions/workflows/tests.yml)

A dependency-free fraud screen that flags **rapid-fire spending** with sliding
**velocity rules**: too many transactions, too much total value, or repeated
identical charges within a time window — the classic card-testing and
account-takeover signals.

## Install

Python 3.10+ standard library only.

```bash
git clone https://github.com/ayondey47/transaction-velocity-checker.git
cd transaction-velocity-checker
```

## Usage

CSV columns: `account`, `timestamp` (ISO 8601), `amount`.

```bash
# More than 5 transactions in any 60-second window
python cli.py transactions.csv --window 60 --max-count 5

# Over $1,000 total in 5 minutes, or the same charge 3+ times (card testing)
python cli.py transactions.csv --window 300 --max-amount 1000 --max-repeats 3
```

```
2 alert(s):
  [acct_42] 2026-06-17T12:00:05  6 txns in 60s (> 5)
  [acct_99] 2026-06-17T12:01:10  5x amount 1.00 in 60s (> 3)
```

The CLI exits non-zero when any alert fires, so it slots into a pipeline.

## Library use

```python
from velocitykit import VelocityRule, check, parse_csv

rule = VelocityRule(window_seconds=60, max_count=5, max_repeats=3)
alerts = check(parse_csv("transactions.csv"), rule)
for a in alerts:
    print(a.account, a.reason, a.window_count, a.window_amount)
```

Each account is evaluated independently and transactions are sorted by time
internally, so input order doesn't matter. The window is inclusive of both
endpoints (two events exactly `window_seconds` apart count together). A rule
must set at least one of `max_count`, `max_amount`, or `max_repeats`.

## Tests

```bash
python -m pytest
```

13 tests cover count/amount/repeat breaches, the window correctly sliding old
transactions out, per-account isolation, unsorted input, the inclusive window
boundary, CSV parsing (quoted thousands separators, trailing-`Z` timestamps),
and rule/CSV validation.

## License

MIT — see [LICENSE](LICENSE).
