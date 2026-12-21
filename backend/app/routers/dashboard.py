from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import LOGIN
from app.schemas.asset import AssetOut
from app.schemas.common import ListResponse
from app.schemas.budget import RecommendationsResponse
from app.schemas.dashboard import AssetDistribution, DashboardSummary, ExpensesResponse
from app.schemas.subscription import SubscriptionOut
from app.services import dashboard as service
from app.services.recommendations import recommendations as build_recommendations

router = APIRouter(prefix="/dashboard", tags=["Dashboard"], dependencies=LOGIN)


@router.get("/summary", response_model=DashboardSummary, summary="The 12 summary cards (plus a few extras)")
def summary(db: Session = Depends(get_db)):
    return service.summary(db)


@router.get("/expenses", response_model=ExpensesResponse,
            summary="Monthly/annual equivalent spend of Active subscriptions by category and provider")
def expenses(db: Session = Depends(get_db)):
    return service.expenses(db)


@router.get("/upcoming-renewals", response_model=ListResponse[SubscriptionOut],
            summary="Active subscriptions renewing within the next N days (IST, default 30)")
def upcoming_renewals(days: int = Query(30, ge=0, le=366), db: Session = Depends(get_db)):
    items = service.upcoming_renewals(db, days)
    return {"items": items, "count": len(items)}


@router.get("/warranty-expiring", response_model=ListResponse[AssetOut],
            summary="Non-retired assets whose warranty ends within the next N days (IST, default 30)")
def warranty_expiring(days: int = Query(30, ge=0, le=366), db: Session = Depends(get_db)):
    items = service.warranty_expiring(db, days)
    return {"items": items, "count": len(items)}


@router.get("/asset-distribution", response_model=AssetDistribution,
            summary="Asset counts by category and by status")
def asset_distribution(db: Session = Depends(get_db)):
    return service.asset_distribution(db)


@router.get("/license-utilization", response_model=ListResponse[SubscriptionOut],
            summary="Licence utilisation of Active subscriptions, lowest first")
def license_utilization(db: Session = Depends(get_db)):
    items = service.license_utilization(db)
    return {"items": items, "count": len(items)}


@router.get("/recommendations", response_model=RecommendationsResponse,
            summary="Cost-saving suggestions for Active subscriptions, most important first")
def recommendations(db: Session = Depends(get_db)):
    return build_recommendations(db)
