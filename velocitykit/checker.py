"""Sliding-window velocity checks over a stream of transactions.

A velocity rule fires when, within any window of ``window_seconds`` ending on a
transaction, a single account exceeds a count and/or total-amount threshold, or
repeats the same amount too many times (a card-testing signal).
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Iterable, List, Optional


@dataclass(frozen=True)
class Transaction:
    account: str
    timestamp: datetime
    amount: float

    @property
    def epoch(self) -> float:
        return self.timestamp.timestamp()


@dataclass(frozen=True)
class VelocityRule:
    """Thresholds for a sliding window.

    window_seconds:   width of the look-back window
    max_count:        max transactions allowed in the window (None = no limit)
    max_amount:       max total value allowed in the window (None = no limit)
    max_repeats:      max identical amounts allowed in the window (None = off)
    """

    window_seconds: int = 60
    max_count: Optional[int] = 5
    max_amount: Optional[float] = None
    max_repeats: Optional[int] = None

    def __post_init__(self) -> None:
        if self.window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        if all(x is None for x in (self.max_count, self.max_amount, self.max_repeats)):
            raise ValueError("at least one threshold must be set")


@dataclass(frozen=True)
class Alert:
    account: str
    timestamp: datetime
    reason: str
    window_count: int
    window_amount: float


def _parse_dt(value: str) -> datetime:
    value = value.strip()
    # Accept ISO 8601, with or without a trailing 'Z'.
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"unparseable timestamp: {value!r}") from exc


def parse_csv(path: str) -> List[Transaction]:
    """Read transactions from a CSV with columns: account, timestamp, amount."""
    out: List[Transaction] = []
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        required = {"account", "timestamp", "amount"}
        if not required.issubset({c.strip() for c in (reader.fieldnames or [])}):
            raise ValueError(f"CSV must have columns: {sorted(required)}")
        for row in reader:
            out.append(Transaction(
                account=row["account"].strip(),
                timestamp=_parse_dt(row["timestamp"]),
                amount=float(str(row["amount"]).replace(",", "").strip()),
            ))
    return out


def check(transactions: Iterable[Transaction], rule: VelocityRule) -> List[Alert]:
    """Return one alert per transaction that breaches *rule*.

    Each account is evaluated independently; transactions are sorted by time
    within an account so input order does not matter.
    """
    by_account: Dict[str, List[Transaction]] = {}
    for txn in transactions:
        by_account.setdefault(txn.account, []).append(txn)

    alerts: List[Alert] = []
    for account, txns in by_account.items():
        txns.sort(key=lambda t: t.epoch)
        start = 0
        for end, txn in enumerate(txns):
            # Shrink the window from the left until it fits window_seconds.
            while txn.epoch - txns[start].epoch > rule.window_seconds:
                start += 1
            window = txns[start:end + 1]
            count = len(window)
            total = sum(t.amount for t in window)

            reasons: List[str] = []
            if rule.max_count is not None and count > rule.max_count:
                reasons.append(
                    f"{count} txns in {rule.window_seconds}s (> {rule.max_count})"
                )
            if rule.max_amount is not None and total > rule.max_amount:
                reasons.append(
                    f"{total:.2f} total in {rule.window_seconds}s (> {rule.max_amount:.2f})"
                )
            if rule.max_repeats is not None:
                repeats = sum(1 for t in window if t.amount == txn.amount)
                if repeats > rule.max_repeats:
                    reasons.append(
                        f"{repeats}x amount {txn.amount:.2f} in {rule.window_seconds}s "
                        f"(> {rule.max_repeats})"
                    )
            if reasons:
                alerts.append(Alert(
                    account=account,
                    timestamp=txn.timestamp,
                    reason="; ".join(reasons),
                    window_count=count,
                    window_amount=round(total, 2),
                ))
    alerts.sort(key=lambda a: (a.account, a.timestamp))
    return alerts
