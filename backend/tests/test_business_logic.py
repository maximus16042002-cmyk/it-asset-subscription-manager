"""Unit tests for the pure calculation functions (no database)."""
from datetime import date
from decimal import Decimal

import pytest

from app.services import finance
from app.services.dates import add_months, next_renewal_date

pytestmark = pytest.mark.unit


# ------------------------------------------------------------ renewal dates
@pytest.mark.parametrize("cycle, expected", [
    ("Monthly", date(2027, 2, 15)),
    ("Quarterly", date(2027, 4, 15)),
    ("Half-Yearly", date(2027, 7, 15)),
    ("Yearly", date(2028, 1, 15)),
])
def test_renewal_table_from_brief(cycle, expected):
    assert next_renewal_date(date(2027, 1, 15), cycle) == expected


def test_month_end_is_clamped_not_overflowed():
    assert add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)  # leap year
    assert add_months(date(2027, 8, 31), 1) == date(2027, 9, 30)


def test_year_rollover():
    assert next_renewal_date(date(2026, 12, 20), "Monthly") == date(2027, 1, 20)
    assert next_renewal_date(date(2026, 11, 30), "Quarterly") == date(2027, 2, 28)


def test_clamped_date_goes_back_to_start_day():
    # Started on the 31st: Feb renewal was clamped to the 28th, March must be the 31st again.
    assert next_renewal_date(date(2027, 2, 28), "Monthly", start_date=date(2027, 1, 31)) == date(2027, 3, 31)


def test_manual_renewal_date_is_respected():
    # Renewal date moved by hand to the 28th of a long month: keep the 28th.
    assert next_renewal_date(date(2027, 3, 28), "Monthly", start_date=date(2027, 1, 31)) == date(2027, 4, 28)


# ------------------------------------------------------------ expenses
def test_expense_example_from_brief():
    subs = [(Decimal("10000"), "Monthly"), (Decimal("24000"), "Yearly"), (Decimal("30000"), "Quarterly")]
    monthly = [finance.monthly_equivalent(c, cy) for c, cy in subs]
    annual = [finance.annual_equivalent(c, cy) for c, cy in subs]
    assert monthly == [Decimal(10000), Decimal(2000), Decimal(10000)]
    assert annual == [Decimal(120000), Decimal(24000), Decimal(120000)]
    assert sum(monthly) == Decimal(22000)
    assert sum(annual) == Decimal(264000)


def test_half_yearly():
    assert finance.monthly_equivalent(Decimal("42000"), "Half-Yearly") == Decimal(7000)
    assert finance.annual_equivalent(Decimal("42000"), "Half-Yearly") == Decimal(84000)


def test_rounding_happens_only_at_the_end():
    # 1499 / 12 = 124.9166..., shown as 124.92
    assert finance.money(finance.monthly_equivalent(Decimal("1499"), "Yearly")) == Decimal("124.92")
    # three of them: sum first (374.75), then round -> 374.75, not 3 * 124.92 = 374.76
    total = sum(finance.monthly_equivalent(Decimal("1499"), "Yearly") for _ in range(3))
    assert finance.money(total) == Decimal("374.75")


# ------------------------------------------------------------ licences
def test_license_utilization_example_from_brief():
    assert finance.unused_licenses(20, 12) == 8
    assert finance.license_utilization_pct(20, 12) == Decimal(60)
    assert not finance.is_low_utilization(20, 12)


def test_low_utilization_threshold_is_strictly_below_50():
    assert finance.is_low_utilization(10, 4)       # 40%
    assert not finance.is_low_utilization(10, 5)   # exactly 50% is not "below 50%"


def test_unused_license_cost():
    # 10,000 per month, 8 of 20 unused -> 4,000
    assert finance.unused_license_monthly_cost(Decimal("10000"), "Monthly", 20, 12) == Decimal(4000)
    # yearly 24,000 -> 2,000/month, 6 of 15 unused -> 800
    assert finance.unused_license_monthly_cost(Decimal("24000"), "Yearly", 15, 9) == Decimal(800)
    assert finance.unused_license_monthly_cost(Decimal("5000"), "Monthly", 5, 5) == Decimal(0)


def test_contains_pattern_escapes_like_wildcards():
    from app.services.search import contains_pattern
    assert contains_pattern("  mac ") == "%mac%"
    assert contains_pattern("50%") == "%50\\%%"
    assert contains_pattern("a_b") == "%a\\_b%"
    assert contains_pattern("c:\\x") == "%c:\\\\x%"
