#!/usr/bin/env python3
"""Command-line interface for velocitykit.

    python cli.py transactions.csv --window 60 --max-count 5
    python cli.py transactions.csv --window 300 --max-amount 1000 --max-repeats 3

CSV columns: account, timestamp (ISO 8601), amount.
"""
import argparse

from velocitykit import VelocityRule, check, parse_csv


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Transaction velocity fraud screen.")
    parser.add_argument("csv", help="CSV with account, timestamp, amount")
    parser.add_argument("--window", type=int, default=60,
                        help="sliding window in seconds (default 60)")
    parser.add_argument("--max-count", type=int, default=None,
                        help="alert above this many txns per window")
    parser.add_argument("--max-amount", type=float, default=None,
                        help="alert above this total amount per window")
    parser.add_argument("--max-repeats", type=int, default=None,
                        help="alert above this many identical amounts per window")
    args = parser.parse_args(argv)

    if args.max_count is None and args.max_amount is None and args.max_repeats is None:
        args.max_count = 5  # sensible default

    rule = VelocityRule(
        window_seconds=args.window,
        max_count=args.max_count,
        max_amount=args.max_amount,
        max_repeats=args.max_repeats,
    )
    txns = parse_csv(args.csv)
    alerts = check(txns, rule)

    if not alerts:
        print(f"No velocity alerts across {len(txns)} transactions.")
        return 0

    print(f"{len(alerts)} alert(s):")
    for a in alerts:
        print(f"  [{a.account}] {a.timestamp.isoformat()}  {a.reason}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
