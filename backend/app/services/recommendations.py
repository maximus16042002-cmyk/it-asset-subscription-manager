"""Subscription cost optimisation recommendations (bonus feature).

Simple, explainable rules over Active subscriptions. A saving amount is
only given when it follows from our own data (cost and license counts);
we never invent vendor discounts. Each subscription contributes to the
total saving at most once, so the total is not double counted.

Rules
  cancel_unused          0 of N licenses used -> cancel or pause.
                         Saving = full monthly equivalent.
  reduce_licenses        under 50% of licenses used -> cut down to what is used.
                         Saving = monthly cost of the unused licenses.
  review_before_renewal  one of the two cases above AND it renews within
                         30 days -> review before the next charge (no extra saving).
  consolidate            2+ Active subscriptions in the same category
                         -> check for overlap (saving unknown).
  annual_billing         billed Monthly for 12+ months -> ask about yearly
                         pricing (saving unknown).
"""
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import BillingCycle, SubscriptionStatus
from app.models import Subscription
from app.services import dates, finance
from app.services.dates import add_months

RENEWAL_WINDOW_DAYS = 30
_SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def _inr(amount: Decimal) -> str:
    return f"₹{finance.money(amount):,.2f}"


def recommendations(db: Session) -> dict:
    today = dates.today_ist()
    active = db.scalars(select(Subscription).where(
        Subscription.subscription_status == SubscriptionStatus.ACTIVE.value
    ).order_by(Subscription.subscription_name)).all()

    items: list[dict] = []
    total_saving = Decimal(0)

    for s in active:
        monthly = finance.monthly_equivalent(s.subscription_cost, s.billing_cycle)
        total, used = s.total_licenses, s.used_licenses
        flagged = False

        if used == 0:
            flagged = True
            total_saving += monthly
            items.append({
                "type": "cancel_unused", "severity": "high",
                "title": f"Cancel or pause {s.subscription_name}",
                "detail": f"None of the {total} licenses are in use, but it costs {_inr(monthly)} a month.",
                "subscription_ids": [s.id], "estimated_monthly_saving": monthly,
            })
        elif finance.is_low_utilization(total, used):
            flagged = True
            saving = finance.unused_license_monthly_cost(s.subscription_cost, s.billing_cycle, total, used)
            total_saving += saving
            pct = finance.license_utilization_pct(total, used)
            items.append({
                "type": "reduce_licenses", "severity": "medium",
                "title": f"Reduce {s.subscription_name} from {total} to {used} licenses",
                "detail": (f"Only {used} of {total} licenses are used ({pct:.0f}%). "
                           f"The {total - used} unused licenses cost about {_inr(saving)} a month."),
                "subscription_ids": [s.id], "estimated_monthly_saving": saving,
            })

        days_left = (s.next_renewal_date - today).days
        if flagged and 0 <= days_left <= RENEWAL_WINDOW_DAYS:
            when = "today" if days_left == 0 else f"in {days_left} day{'s' if days_left != 1 else ''}"
            action = "auto-renews" if s.auto_renewal else "is due for renewal"
            items.append({
                "type": "review_before_renewal", "severity": "high",
                "title": f"Review {s.subscription_name} before it renews",
                "detail": (f"It {action} {when} ({s.next_renewal_date:%d %b %Y}). "
                           "Change the license count or cancel before then to avoid paying for unused seats."),
                "subscription_ids": [s.id], "estimated_monthly_saving": None,
            })

        if (s.billing_cycle == BillingCycle.MONTHLY.value
                and add_months(s.subscription_start_date, 12) <= today):
            items.append({
                "type": "annual_billing", "severity": "low",
                "title": f"Ask {s.service_provider} about yearly billing for {s.subscription_name}",
                "detail": ("It has been paid monthly for over a year. Many providers charge less for a yearly plan; "
                           "check their pricing before the next renewal."),
                "subscription_ids": [s.id], "estimated_monthly_saving": None,
            })

    by_category: dict[str, list[Subscription]] = defaultdict(list)
    for s in active:
        by_category[s.subscription_category].append(s)
    for category, subs in sorted(by_category.items()):
        if len(subs) >= 2 and category != "Other":
            names = ", ".join(s.subscription_name for s in subs)
            combined = sum((finance.monthly_equivalent(s.subscription_cost, s.billing_cycle) for s in subs),
                           Decimal(0))
            items.append({
                "type": "consolidate", "severity": "low",
                "title": f"{len(subs)} {category} subscriptions",
                "detail": (f"{names} together cost {_inr(combined)} a month. "
                           "Check whether they overlap and one could replace the other."),
                "subscription_ids": [s.id for s in subs], "estimated_monthly_saving": None,
            })

    items.sort(key=lambda r: (_SEVERITY_ORDER[r["severity"]], -(r["estimated_monthly_saving"] or 0)))
    return {
        "items": items,
        "count": len(items),
        "total_estimated_monthly_saving": total_saving,
        "total_estimated_annual_saving": total_saving * 12,
    }

