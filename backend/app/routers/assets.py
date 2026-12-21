from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ADMIN, LOGIN
from app.enums import AssetCategory, AssetStatus, SortOrder
from app.schemas.asset import AssetCreate, AssetDetail, AssetOut, AssetUpdate, AssignRequest
from app.schemas.common import ListResponse
from app.services import assets as service
from app.services import dates
from app.services.export import ASSET_COLUMNS, csv_response, to_csv

router = APIRouter(prefix="/assets", tags=["IT Assets"], dependencies=LOGIN)

AssetSort = Literal["purchase_price", "purchase_date", "asset_name", "asset_code",
                    "warranty_expiry_date", "created_at"]


@router.post("", response_model=AssetDetail, status_code=status.HTTP_201_CREATED,
             summary="Register a new IT asset (status defaults to Available)", dependencies=ADMIN)
def create_asset(payload: AssetCreate, db: Session = Depends(get_db)):
    return service.create_asset(db, payload)


@router.get("", response_model=ListResponse[AssetOut], summary="List assets with filters, search and sorting")
def list_assets(
    category: AssetCategory | None = None,
    status_: AssetStatus | None = Query(None, alias="status"),
    assigned_employee_id: int | None = Query(None, description="employees.id of the holder"),
    search: str | None = Query(None, description="Matches asset name, asset ID or serial number"),
    sort_by: AssetSort = "asset_code",
    order: SortOrder = SortOrder.ASC,
    db: Session = Depends(get_db),
):
    items = service.list_assets(db, category=category, status=status_, assigned_employee_id=assigned_employee_id,
                                search=search, sort_by=sort_by, order=order)
    return {"items": items, "count": len(items)}


@router.get("/export", summary="Download the asset list as CSV (same filters as the list)",
            response_class=Response, responses={200: {"content": {"text/csv": {}}}})
def export_assets(
    category: AssetCategory | None = None,
    status_: AssetStatus | None = Query(None, alias="status"),
    assigned_employee_id: int | None = None,
    search: str | None = None,
    sort_by: AssetSort = "asset_code",
    order: SortOrder = SortOrder.ASC,
    db: Session = Depends(get_db),
):
    items = service.list_assets(db, category=category, status=status_, assigned_employee_id=assigned_employee_id,
                                search=search, sort_by=sort_by, order=order)
    today = dates.today_ist()
    return csv_response(to_csv(items, ASSET_COLUMNS), "assets", today)


@router.get("/{asset_id}", response_model=AssetDetail, summary="Get one asset with its assignment history")
def get_asset(asset_id: int, db: Session = Depends(get_db)):
    return service.get_asset_detail(db, asset_id)


@router.patch("/{asset_id}", response_model=AssetDetail,
              summary="Update asset details, status or notes (not the assignment)", dependencies=ADMIN)
def update_asset(asset_id: int, payload: AssetUpdate, db: Session = Depends(get_db)):
    return service.update_asset(db, asset_id, payload)


@router.post("/{asset_id}/assign", response_model=AssetDetail,
             summary="Assign an Available asset to an Active employee", dependencies=ADMIN)
def assign_asset(asset_id: int, payload: AssignRequest, db: Session = Depends(get_db)):
    return service.assign_asset(db, asset_id, payload.employee_id)


@router.post("/{asset_id}/unassign", response_model=AssetDetail,
             summary="Unassign an asset (status goes back to Available)", dependencies=ADMIN)
def unassign_asset(asset_id: int, db: Session = Depends(get_db)):
    return service.unassign_asset(db, asset_id)
