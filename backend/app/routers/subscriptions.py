from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ADMIN, LOGIN
from app.enums import BillingCycle, SortOrder, SubscriptionCategory, SubscriptionStatus
from app.schemas.common import ListResponse
from app.schemas.subscription import (
    RenewResponse, SubscriptionCreate, SubscriptionDetail, SubscriptionOut, SubscriptionUpdate,
)
from app.services import dates
from app.services import subscriptions as service
from app.services.export import SUBSCRIPTION_COLUMNS, csv_response, to_csv

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"], dependencies=LOGIN)

SubscriptionSort = Literal["next_renewal_date", "subscription_cost", "subscription_name",
                           "service_provider", "created_at"]


@router.post("", response_model=SubscriptionDetail, status_code=status.HTTP_201_CREATED,
             summary="Register a new subscription", dependencies=ADMIN)
def create_subscription(payload: SubscriptionCreate, db: Session = Depends(get_db)):
    return service.create_subscription(db, payload)


@router.get("", response_model=ListResponse[SubscriptionOut],
            summary="List subscriptions with calculated costs and licence utilisation")
def list_subscriptions(
    status_: SubscriptionStatus | None = Query(None, alias="status"),
    billing_cycle: BillingCycle | None = None,
    category: SubscriptionCategory | None = None,
    search: str | None = Query(None, description="Matches subscription name or provider"),
    low_utilization: bool | None = Query(None, description="true = only subscriptions below 50% utilisation"),
    renewing_within_days: int | None = Query(None, ge=0, le=366),
    sort_by: SubscriptionSort = "next_renewal_date",
    order: SortOrder = SortOrder.ASC,
    db: Session = Depends(get_db),
):
    items = service.list_subscriptions(db, status=status_, billing_cycle=billing_cycle, category=category,
                                       search=search, low_utilization=low_utilization,
                                       renewing_within_days=renewing_within_days, sort_by=sort_by, order=order)
    return {"items": items, "count": len(items)}


@router.get("/export", summary="Download the subscription list as CSV (same filters as the list)",
            response_class=Response, responses={200: {"content": {"text/csv": {}}}})
def export_subscriptions(
    status_: SubscriptionStatus | None = Query(None, alias="status"),
    billing_cycle: BillingCycle | None = None,
    category: SubscriptionCategory | None = None,
    search: str | None = None,
    low_utilization: bool | None = None,
    renewing_within_days: int | None = Query(None, ge=0, le=366),
    sort_by: SubscriptionSort = "next_renewal_date",
    order: SortOrder = SortOrder.ASC,
    db: Session = Depends(get_db),
):
    items = service.list_subscriptions(db, status=status_, billing_cycle=billing_cycle, category=category,
                                       search=search, low_utilization=low_utilization,
                                       renewing_within_days=renewing_within_days, sort_by=sort_by, order=order)
    return csv_response(to_csv(items, SUBSCRIPTION_COLUMNS), "subscriptions", dates.today_ist())


@router.get("/{subscription_id}", response_model=SubscriptionDetail,
            summary="Get one subscription with its renewal history")
def get_subscription(subscription_id: int, db: Session = Depends(get_db)):
    return service.get_subscription_detail(db, subscription_id)


@router.patch("/{subscription_id}", response_model=SubscriptionDetail,
              summary="Update details, status, cost, licence usage, renewal date or auto-renewal", dependencies=ADMIN)
def update_subscription(subscription_id: int, payload: SubscriptionUpdate, db: Session = Depends(get_db)):
    return service.update_subscription(db, subscription_id, payload)


@router.post("/{subscription_id}/renew", response_model=RenewResponse,
             summary="Renew an Active subscription: next renewal date moves forward one billing cycle", dependencies=ADMIN)
def renew_subscription(subscription_id: int, db: Session = Depends(get_db)):
    renewal, detail = service.renew_subscription(db, subscription_id)
    return {
        "message": f"Renewed. Next renewal moved from {renewal.previous_renewal_date:%d %b %Y} "
                   f"to {renewal.new_renewal_date:%d %b %Y}.",
        "renewal": renewal,
        "subscription": detail,
    }
