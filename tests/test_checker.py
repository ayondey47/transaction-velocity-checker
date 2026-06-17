from datetime import datetime, timedelta

import pytest

from velocitykit import Transaction, VelocityRule, check, parse_csv

BASE = datetime(2026, 6, 17, 12, 0, 0)


def _txn(account, offset_s, amount):
    return Transaction(account, BASE + timedelta(seconds=offset_s), amount)


def test_no_alert_under_threshold():
    txns = [_txn("A", i * 30, 10) for i in range(3)]  # spread out
    rule = VelocityRule(window_seconds=60, max_count=5)
    assert check(txns, rule) == []


def test_count_breach_fires():
    # 6 txns within 10 seconds, max_count 5.
    txns = [_txn("A", i, 10) for i in range(6)]
    rule = VelocityRule(window_seconds=60, max_count=5)
    alerts = check(txns, rule)
    assert len(alerts) == 1
    assert alerts[0].account == "A"
    assert alerts[0].window_count == 6


def test_window_slides_out_old_txns():
    # 5 txns at t=0..4, then one at t=120 — second cluster is alone.
    txns = [_txn("A", i, 10) for i in range(5)]
    txns.append(_txn("A", 120, 10))
    rule = VelocityRule(window_seconds=60, max_count=3)
    alerts = check(txns, rule)
    # The lone late txn (count 1 in its window) must not alert.
    assert all(a.window_count > 3 for a in alerts)


def test_amount_breach():
    txns = [_txn("A", i, 400) for i in range(3)]  # 1200 total within 3s
    rule = VelocityRule(window_seconds=60, max_count=None, max_amount=1000)
    alerts = check(txns, rule)
    assert any("total" in a.reason for a in alerts)


def test_repeat_breach_card_testing():
    # Same $1.00 charge five times — card testing.
    txns = [_txn("A", i, 1.00) for i in range(5)]
    rule = VelocityRule(window_seconds=60, max_count=None, max_repeats=3)
    alerts = check(txns, rule)
    assert any("amount" in a.reason for a in alerts)


def test_accounts_evaluated_independently():
    txns = [_txn("A", i, 10) for i in range(3)] + [_txn("B", i, 10) for i in range(3)]
    rule = VelocityRule(window_seconds=60, max_count=5)
    assert check(txns, rule) == []  # neither account exceeds alone


def test_unsorted_input_is_handled():
    txns = [_txn("A", 4, 10), _txn("A", 0, 10), _txn("A", 2, 10),
            _txn("A", 1, 10), _txn("A", 3, 10), _txn("A", 5, 10)]
    rule = VelocityRule(window_seconds=60, max_count=5)
    alerts = check(txns, rule)
    assert len(alerts) == 1


def test_rule_requires_a_threshold():
    with pytest.raises(ValueError):
        VelocityRule(window_seconds=60, max_count=None, max_amount=None, max_repeats=None)


def test_rule_rejects_bad_window():
    with pytest.raises(ValueError):
        VelocityRule(window_seconds=0, max_count=5)


def test_parse_csv(tmp_path):
    p = tmp_path / "txns.csv"
    p.write_text(
        "account,timestamp,amount\n"
        "A,2026-06-17T12:00:00,10.00\n"
        'A,2026-06-17T12:00:01,"1,000.50"\n',  # quoted thousands separator
        encoding="utf-8",
    )
    txns = parse_csv(str(p))
    assert len(txns) == 2
    assert txns[1].amount == pytest.approx(1000.50)


def test_parse_csv_handles_z_suffix(tmp_path):
    p = tmp_path / "txns.csv"
    p.write_text(
        "account,timestamp,amount\nA,2026-06-17T12:00:00Z,5\n", encoding="utf-8"
    )
    txns = parse_csv(str(p))
    assert txns[0].amount == 5.0


def test_parse_csv_missing_columns(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("account,amount\nA,10\n", encoding="utf-8")
    with pytest.raises(ValueError):
        parse_csv(str(p))


def test_boundary_exactly_on_window_edge():
    # Two txns exactly window_seconds apart are both in-window (<=).
    txns = [_txn("A", 0, 10), _txn("A", 60, 10)]
    rule = VelocityRule(window_seconds=60, max_count=1)
    alerts = check(txns, rule)
    assert alerts and alerts[0].window_count == 2
