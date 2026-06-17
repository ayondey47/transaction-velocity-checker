"""velocitykit — dependency-free transaction velocity fraud screening.

Detects rapid-fire spending patterns over a sliding time window: too many
transactions, too much total value, or repeated identical charges — the classic
card-testing and account-takeover signals.
"""
from .checker import (
    Transaction,
    VelocityRule,
    check,
    parse_csv,
)

__all__ = ["Transaction", "VelocityRule", "check", "parse_csv"]
