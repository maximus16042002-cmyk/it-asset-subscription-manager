"""Small helper endpoints for the frontend (dropdown options, health check)."""
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import LOGIN
from app.enums import (
    AssetCategory, AssetStatus, BillingCycle, EmploymentStatus, SubscriptionCategory, SubscriptionStatus,
)
from app.services import dates
from app.services.employees import list_departments

router = APIRouter(tags=["Meta"])


@router.get("/meta/options", summary="Allowed values for every dropdown, plus existing departments",
            dependencies=LOGIN)
def options(db: Session = Depends(get_db)):
    return {
        "employment_statuses": [e.value for e in EmploymentStatus],
        "asset_categories": [e.value for e in AssetCategory],
        "asset_statuses": [e.value for e in AssetStatus],
        "subscription_categories": [e.value for e in SubscriptionCategory],
        "billing_cycles": [e.value for e in BillingCycle],
        "subscription_statuses": [e.value for e in SubscriptionStatus],
        "departments": list_departments(db),
        "today": dates.today_ist(),
    }


@router.get("/health", summary="Checks the API and the database connection")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "today_ist": dates.today_ist()}
