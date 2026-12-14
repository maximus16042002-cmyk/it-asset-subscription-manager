"""Dashboard numbers. Everything is computed from the database on each request.

Asset figures are SQL aggregates (COUNT / SUM ... GROUP BY).
Subscription figures loop over the Active rows and reuse the same
finance.py functions used for a single subscription, so the dashboard
and the list page can never disagree.
"""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.enums import AssetCategory, AssetStatus, SubscriptionStatus
from app.models import Asset, Subscription
from app.services import assets as asset_service
from app.services import dates, finance
from app.services import subscriptions as sub_service

WINDOW_DAYS = 30


def _active_subscriptions(db: Session) -> list[Subscription]:
    return list(db.scalars(select(Subscription).where(
        Subscription.subscription_status == SubscriptionStatus.ACTIVE.value)))


def summary(db: Session) -> dict:
    today = dates.today_ist()
    window_end = today + timedelta(days=WINDOW_DAYS)

    status_counts = dict(db.execute(select(Asset.asset_status, func.count()).group_by(Asset.asset_status)).all())
    total_assets = sum(status_counts.values())
    purchase_value = db.scalar(select(func.coalesce(func.sum(Asset.purchase_price), 0)))
    warranty_expiring = db.scalar(select(func.count()).select_from(Asset).where(
        Asset.asset_status != AssetStatus.RETIRED.value,
        Asset.warranty_expiry_date.between(today, window_end)))

    active = _active_subscriptions(db)
    monthly = sum((finance.monthly_equivalent(s.subscription_cost, s.billing_cycle) for s in active), Decimal(0))
    annual = sum((finance.annual_equivalent(s.subscription_cost, s.billing_cycle) for s in active), Decimal(0))
    unused = sum(finance.unused_licenses(s.total_licenses, s.used_licenses) for s in active)
    unused_cost = sum((finance.unused_license_monthly_cost(s.subscription_cost, s.billing_cycle,
                                                           s.total_licenses, s.used_licenses) for s in active),
                      Decimal(0))
    renewing = sum(1 for s in active if today <= s.next_renewal_date <= window_end)
    low_util = sum(1 for s in active if finance.is_low_utilization(s.total_licenses, s.used_licenses))

    return {
        "as_of_date": today,
        "timezone": "Asia/Kolkata",
        "total_assets": total_assets,
        "assigned_assets": status_counts.get(AssetStatus.ASSIGNED.value, 0),
        "available_assets": status_counts.get(AssetStatus.AVAILABLE.value, 0),
        "under_maintenance_assets": status_counts.get(AssetStatus.UNDER_MAINTENANCE.value, 0),
        "retired_assets": status_counts.get(AssetStatus.RETIRED.value, 0),
        "total_asset_purchase_value": purchase_value,
        "active_subscriptions": len(active),
        "monthly_subscription_expense": monthly,
        "annual_subscription_expense": annual,
        "subscriptions_renewing_30_days": renewing,
        "warranties_expiring_30_days": warranty_expiring,
        "total_unused_licenses": unused,
        "monthly_unused_license_cost": unused_cost,
        "low_utilization_subscriptions": low_util,
    }


def expenses(db: Session) -> dict:
    """Monthly / annual equivalent spend of Active subscriptions, grouped two ways."""
    active = _active_subscriptions(db)
    by_category: dict[str, dict] = defaultdict(lambda: {"monthly": Decimal(0), "annual": Decimal(0), "count": 0})
    by_provider: dict[str, dict] = defaultdict(lambda: {"monthly": Decimal(0), "annual": Decimal(0), "count": 0})
    for s in active:
        m = finance.monthly_equivalent(s.subscription_cost, s.billing_cycle)
        a = finance.annual_equivalent(s.subscription_cost, s.billing_cycle)
        for bucket in (by_category[s.subscription_category], by_provider[s.service_provider]):
            bucket["monthly"] += m
            bucket["annual"] += a
            bucket["count"] += 1

    def rows(groups: dict, key: str) -> list[dict]:
        out = [{key: k, "monthly_equivalent": v["monthly"], "annual_equivalent": v["annual"],
                "subscription_count": v["count"]} for k, v in groups.items()]
        return sorted(out, key=lambda r: r["monthly_equivalent"], reverse=True)

    total_monthly = sum((g["monthly"] for g in by_category.values()), Decimal(0))
    total_annual = sum((g["annual"] for g in by_category.values()), Decimal(0))
    return {
        "currency": "INR",
        "total_monthly_equivalent": total_monthly,
        "total_annual_equivalent": total_annual,
        "by_category": rows(by_category, "category"),
        "by_provider": rows(by_provider, "service_provider"),
    }


def upcoming_renewals(db: Session, days: int = WINDOW_DAYS) -> list[dict]:
    """Active subscriptions whose next renewal is between today and today + days (inclusive)."""
    today = dates.today_ist()
    q = (select(Subscription)
         .where(Subscription.subscription_status == SubscriptionStatus.ACTIVE.value,
                Subscription.next_renewal_date.between(today, today + timedelta(days=days)))
         .order_by(Subscription.next_renewal_date, Subscription.id))
    return [sub_service.to_out(s, today) for s in db.scalars(q)]


def warranty_expiring(db: Session, days: int = WINDOW_DAYS) -> list[dict]:
    """Non-retired assets whose warranty ends between today and today + days (inclusive)."""
    today = dates.today_ist()
    q = (select(Asset).options(selectinload(Asset.assigned_employee))
         .where(Asset.asset_status != AssetStatus.RETIRED.value,
                Asset.warranty_expiry_date.between(today, today + timedelta(days=days)))
         .order_by(Asset.warranty_expiry_date, Asset.id))
    return [asset_service.to_out(a, today) for a in db.scalars(q)]


def asset_distribution(db: Session) -> dict:
    by_cat = dict(db.execute(select(Asset.asset_category, func.count()).group_by(Asset.asset_category)).all())
    by_status = dict(db.execute(select(Asset.asset_status, func.count()).group_by(Asset.asset_status)).all())
    value_by_cat = dict(db.execute(
        select(Asset.asset_category, func.sum(Asset.purchase_price)).group_by(Asset.asset_category)).all())
    # Return every category/status (with 0s) so charts keep a stable order.
    return {
        "by_category": [{"category": c.value, "count": by_cat.get(c.value, 0),
                         "purchase_value": value_by_cat.get(c.value, Decimal(0))} for c in AssetCategory],
        "by_status": [{"status": s.value, "count": by_status.get(s.value, 0)} for s in AssetStatus],
    }


def license_utilization(db: Session) -> list[dict]:
    today = dates.today_ist()
    rows = [sub_service.to_out(s, today) for s in _active_subscriptions(db)]
    return sorted(rows, key=lambda r: r["license_utilization_pct"])
