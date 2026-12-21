"""Monthly technology budget vs spend (bonus feature).

Spend for a month =
    subscription spend  - monthly equivalent of every currently Active
                          subscription (same formula as the dashboard)
  + asset purchases     - purchase price of assets whose purchase_date
                          falls in that month

Note: there is no history of when a subscription was active, so the
subscription part always reflects today's Active subscriptions. Asset
purchases are exact for every month. The API says this in `basis_note`.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.enums import SubscriptionStatus
from app.models import Asset, MonthlyBudget, Subscription
from app.schemas.budget import BudgetSet
from app.services import dates, finance

NEAR_LIMIT_PCT = Decimal(90)
HISTORY_MONTHS = 6
BASIS_NOTE = ("Subscription spend uses the monthly equivalent of subscriptions that are Active today; "
              "asset purchases are the assets bought in that month.")


def month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def first_of_month(d: date) -> date:
    return d.replace(day=1)


def _subscription_spend(db: Session) -> tuple[Decimal, dict[str, Decimal]]:
    active = db.scalars(select(Subscription).where(
        Subscription.subscription_status == SubscriptionStatus.ACTIVE.value)).all()
    by_category: dict[str, Decimal] = defaultdict(Decimal)
    for s in active:
        by_category[s.subscription_category] += finance.monthly_equivalent(s.subscription_cost, s.billing_cycle)
    return sum(by_category.values(), Decimal(0)), by_category


def _asset_purchases(db: Session, start: date, end_exclusive: date) -> tuple[Decimal, int]:
    total, count = db.execute(
        select(func.coalesce(func.sum(Asset.purchase_price), 0), func.count())
        .where(Asset.purchase_date >= start, Asset.purchase_date < end_exclusive)).one()
    return Decimal(total), count


def status_for(budget: Decimal | None, spend: Decimal) -> str:
    if budget is None:
        return "No budget set"
    pct = spend * 100 / budget
    if pct > 100:
        return "Over budget"
    if pct >= NEAR_LIMIT_PCT:
        return "Near limit"
    return "Under budget"


def report(db: Session, month_start: date) -> dict:
    sub_spend, by_category = _subscription_spend(db)

    history_starts = [dates.add_months(month_start, -i) for i in range(HISTORY_MONTHS - 1, -1, -1)]
    budgets = {b.budget_month: b for b in db.scalars(select(MonthlyBudget).where(
        MonthlyBudget.budget_month.in_(history_starts)))}

    history = []
    for start in history_starts:
        purchases, _ = _asset_purchases(db, start, dates.add_months(start, 1))
        row = budgets.get(start)
        history.append({"month": month_key(start), "budget": row.amount if row else None,
                        "asset_purchases": purchases, "subscription_spend": sub_spend,
                        "total_spend": purchases + sub_spend})

    purchases, purchase_count = _asset_purchases(db, month_start, dates.add_months(month_start, 1))
    total = sub_spend + purchases
    current = budgets.get(month_start)
    amount = current.amount if current else None

    categories = [{"category": c, "amount": v} for c, v in sorted(by_category.items(), key=lambda kv: -kv[1])]
    if purchases:
        categories.append({"category": "Asset purchases", "amount": purchases})

    return {
        "month": month_key(month_start),
        "month_start": month_start,
        "budget": amount,
        "budget_notes": current.notes if current else None,
        "subscription_spend": sub_spend,
        "asset_purchases": purchases,
        "asset_purchase_count": purchase_count,
        "total_spend": total,
        "remaining": (amount - total) if amount is not None else None,
        "used_pct": (total * 100 / amount) if amount else None,
        "status": status_for(amount, total),
        "spend_by_category": categories,
        "history": history,
        "basis_note": BASIS_NOTE,
    }


def _out(row: MonthlyBudget) -> dict:
    return {"month": month_key(row.budget_month), "amount": row.amount, "notes": row.notes,
            "updated_at": row.updated_at}


def list_budgets(db: Session) -> list[dict]:
    return [_out(b) for b in db.scalars(select(MonthlyBudget).order_by(MonthlyBudget.budget_month.desc()))]


def set_budget(db: Session, month_start: date, payload: BudgetSet) -> dict:
    """Create or replace the budget for one month."""
    row = db.get(MonthlyBudget, month_start)
    if row is None:
        row = MonthlyBudget(budget_month=month_start)
        db.add(row)
    row.amount = payload.amount
    row.notes = payload.notes
    db.commit()
    db.refresh(row)
    return _out(row)
