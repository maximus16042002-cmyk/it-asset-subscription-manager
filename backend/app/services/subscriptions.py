"""Subscription business logic: create, update, list, renew."""
from datetime import date, timedelta

from sqlalchemy import asc, desc, or_, select
from sqlalchemy.orm import Session

from app.enums import BillingCycle, SortOrder, SubscriptionCategory, SubscriptionStatus
from app.errors import conflict, is_valid_id, not_found, reject_nulls, validation_error
from app.models import Subscription, SubscriptionRenewal
from app.schemas.subscription import SubscriptionCreate, SubscriptionUpdate
from app.services import dates, finance
from app.services.search import ESCAPE, contains_pattern

SORTABLE = {
    "next_renewal_date": Subscription.next_renewal_date,
    "subscription_cost": Subscription.subscription_cost,
    "subscription_name": Subscription.subscription_name,
    "service_provider": Subscription.service_provider,
    "created_at": Subscription.created_at,
}


def get_subscription_or_404(db: Session, sub_pk: int, lock: bool = False) -> Subscription:
    if not is_valid_id(sub_pk):
        raise not_found("Subscription", sub_pk)
    q = select(Subscription).where(Subscription.id == sub_pk)
    if lock:
        q = q.with_for_update()
    sub = db.scalar(q)
    if sub is None:
        raise not_found("Subscription", sub_pk)
    return sub


def to_out(sub: Subscription, today: date, include_history: bool = False) -> dict:
    """Row values plus every calculated field the UI needs."""
    cost, cycle = sub.subscription_cost, sub.billing_cycle
    total, used = sub.total_licenses, sub.used_licenses
    data = {c: getattr(sub, c) for c in (
        "id", "subscription_name", "service_provider", "subscription_category", "subscription_cost",
        "billing_cycle", "subscription_start_date", "next_renewal_date", "total_licenses",
        "used_licenses", "subscription_status", "auto_renewal", "notes", "created_at", "updated_at")}
    data.update(
        monthly_equivalent_cost=finance.monthly_equivalent(cost, cycle),
        annual_equivalent_cost=finance.annual_equivalent(cost, cycle),
        unused_licenses=finance.unused_licenses(total, used),
        license_utilization_pct=finance.license_utilization_pct(total, used),
        low_utilization=finance.is_low_utilization(total, used),
        unused_license_monthly_cost=finance.unused_license_monthly_cost(cost, cycle, total, used),
        days_until_renewal=(sub.next_renewal_date - today).days,
        # Only Active subscriptions are counted in recurring expenses.
        counts_toward_expenses=sub.subscription_status == SubscriptionStatus.ACTIVE.value,
    )
    if include_history:
        data["renewal_history"] = sub.renewals
    return data


def _check_rules(cost, total: int, used: int, start: date, next_renewal: date) -> None:
    """Cross-field rules, checked on create and on every update (after merging)."""
    errors = []
    if used > total:
        errors.append({"field": "used_licenses",
                       "message": f"Used licenses ({used}) cannot exceed purchased licenses ({total})"})
    if next_renewal < start:
        errors.append({"field": "next_renewal_date",
                       "message": "Next renewal date cannot be earlier than the subscription start date"})
    if errors:
        raise validation_error(errors)


def list_subscriptions(db: Session, *, status: SubscriptionStatus | None, billing_cycle: BillingCycle | None,
                       category: SubscriptionCategory | None, search: str | None, low_utilization: bool | None,
                       renewing_within_days: int | None, sort_by: str, order: SortOrder) -> list[dict]:
    q = select(Subscription)
    if status:
        q = q.where(Subscription.subscription_status == status.value)
    if billing_cycle:
        q = q.where(Subscription.billing_cycle == billing_cycle.value)
    if category:
        q = q.where(Subscription.subscription_category == category.value)
    if search:
        like = contains_pattern(search)
        q = q.where(or_(Subscription.subscription_name.ilike(like, escape=ESCAPE),
                        Subscription.service_provider.ilike(like, escape=ESCAPE)))
    today = dates.today_ist()
    if renewing_within_days is not None:
        q = q.where(Subscription.next_renewal_date.between(today, today + timedelta(days=renewing_within_days)))
    column = SORTABLE[sort_by]
    q = q.order_by(desc(column) if order == SortOrder.DESC else asc(column), Subscription.id)
    rows = [to_out(s, today) for s in db.scalars(q).all()]
    if low_utilization is not None:
        rows = [r for r in rows if r["low_utilization"] == low_utilization]
    return rows


def get_subscription_detail(db: Session, sub_pk: int) -> dict:
    return to_out(get_subscription_or_404(db, sub_pk), dates.today_ist(), include_history=True)


def create_subscription(db: Session, payload: SubscriptionCreate) -> dict:
    _check_rules(payload.subscription_cost, payload.total_licenses, payload.used_licenses,
                 payload.subscription_start_date, payload.next_renewal_date)
    data = {k: (v.value if hasattr(v, "value") else v) for k, v in payload.model_dump().items()}
    sub = Subscription(**data)
    db.add(sub)
    db.commit()
    return get_subscription_detail(db, sub.id)


def update_subscription(db: Session, sub_pk: int, payload: SubscriptionUpdate) -> dict:
    sub = get_subscription_or_404(db, sub_pk, lock=True)
    changes = payload.model_dump(exclude_unset=True)
    reject_nulls(changes)  # null clears notes; null for any other field is a 422
    merged = lambda f: changes.get(f, getattr(sub, f))  # noqa: E731 - new value if sent, else current
    _check_rules(merged("subscription_cost"), merged("total_licenses"), merged("used_licenses"),
                 merged("subscription_start_date"), merged("next_renewal_date"))
    for field, value in changes.items():
        setattr(sub, field, value.value if hasattr(value, "value") else value)
    db.commit()
    return get_subscription_detail(db, sub.id)


def renew_subscription(db: Session, sub_pk: int) -> tuple[SubscriptionRenewal, dict]:
    """Move next_renewal_date forward by one billing cycle and record it."""
    sub = get_subscription_or_404(db, sub_pk, lock=True)
    if sub.subscription_status != SubscriptionStatus.ACTIVE.value:
        raise conflict(f"Only Active subscriptions can be renewed (this one is "
                       f"'{sub.subscription_status}'). Set it to Active first.", "subscription_status")

    previous = sub.next_renewal_date
    new_date = dates.next_renewal_date(previous, sub.billing_cycle, sub.subscription_start_date)
    renewal = SubscriptionRenewal(
        subscription_id=sub.id, previous_renewal_date=previous, new_renewal_date=new_date,
        billing_cycle=sub.billing_cycle, cost_at_renewal=sub.subscription_cost,
    )
    sub.next_renewal_date = new_date
    db.add(renewal)
    db.commit()
    db.refresh(renewal)
    return renewal, get_subscription_detail(db, sub.id)
