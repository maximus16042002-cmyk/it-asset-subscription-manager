"""IT asset business logic: create, update, list, assign, unassign."""
from datetime import date, datetime, timezone

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.enums import AssetCategory, AssetStatus, EmploymentStatus, SortOrder
from app.errors import conflict, is_valid_id, not_found, reject_nulls, validation_error
from app.models import Asset, AssetAssignment, Employee
from app.schemas.asset import AssetCreate, AssetUpdate
from app.services import dates
from app.services.search import ESCAPE, contains_pattern
from app.services.employees import get_employee_or_404

WARRANTY_ALERT_DAYS = 30

# Columns the list endpoint can sort by (?sort_by=...).
SORTABLE = {
    "purchase_price": Asset.purchase_price,
    "purchase_date": Asset.purchase_date,
    "asset_name": Asset.asset_name,
    "asset_code": Asset.asset_code,
    "warranty_expiry_date": Asset.warranty_expiry_date,
    "created_at": Asset.created_at,
}


# ---------------------------------------------------------------- helpers
def get_asset_or_404(db: Session, asset_pk: int, lock: bool = False) -> Asset:
    if not is_valid_id(asset_pk):
        raise not_found("Asset", asset_pk)
    q = select(Asset).where(Asset.id == asset_pk)
    if lock:
        # SELECT ... FOR UPDATE: a second request trying to assign the same
        # asset waits here until the first one commits, then sees the new status.
        q = q.with_for_update()
    asset = db.scalar(q)
    if asset is None:
        raise not_found("Asset", asset_pk)
    return asset


def to_out(asset: Asset, today: date, include_history: bool = False) -> dict:
    days_left = (asset.warranty_expiry_date - today).days
    data = {c: getattr(asset, c) for c in (
        "id", "asset_code", "asset_name", "asset_category", "brand", "model", "serial_number",
        "purchase_date", "purchase_price", "warranty_expiry_date", "asset_status",
        "assigned_employee_id", "assigned_employee", "notes", "created_at", "updated_at")}
    data["warranty_days_left"] = days_left
    data["warranty_expiring_soon"] = (
        0 <= days_left <= WARRANTY_ALERT_DAYS and asset.asset_status != AssetStatus.RETIRED.value
    )
    if include_history:
        data["assignment_history"] = asset.assignments
    return data


def _check_dates(purchase_date: date, warranty_expiry_date: date) -> None:
    errors = []
    if warranty_expiry_date < purchase_date:
        errors.append({"field": "warranty_expiry_date",
                       "message": "Warranty expiry date cannot be earlier than the purchase date"})
    if purchase_date > dates.today_ist():
        errors.append({"field": "purchase_date", "message": "Purchase date cannot be in the future"})
    if errors:
        raise validation_error(errors)


def _ensure_code_unique(db: Session, code: str, exclude_pk: int | None = None) -> None:
    q = select(Asset.id).where(func.upper(Asset.asset_code) == code.upper())
    if exclude_pk:
        q = q.where(Asset.id != exclude_pk)
    if db.scalar(q):
        raise conflict(f"Asset ID '{code}' is already in use", "asset_code")


def _check_can_assign(asset: Asset, employee: Employee) -> None:
    if employee.employment_status != EmploymentStatus.ACTIVE.value:
        raise conflict(f"{employee.employee_name} ({employee.employee_id}) is Inactive. "
                       "Only active employees can receive assets.", "employee_id")
    if asset.asset_status == AssetStatus.ASSIGNED.value:
        holder = asset.assigned_employee
        who = f"{holder.employee_name} ({holder.employee_id})" if holder else "another employee"
        raise conflict(f"Asset {asset.asset_code} is already assigned to {who}. Unassign it first.",
                       "asset_status")
    if asset.asset_status != AssetStatus.AVAILABLE.value:
        raise conflict(f"Asset {asset.asset_code} is '{asset.asset_status}' and cannot be assigned. "
                       "Only Available assets can be assigned.", "asset_status")


def _assign(db: Session, asset: Asset, employee: Employee) -> None:
    _check_can_assign(asset, employee)
    asset.assigned_employee_id = employee.id
    asset.asset_status = AssetStatus.ASSIGNED.value
    db.add(AssetAssignment(asset=asset, employee_id=employee.id))


# ---------------------------------------------------------------- queries
def list_assets(db: Session, *, category: AssetCategory | None, status: AssetStatus | None,
                assigned_employee_id: int | None, search: str | None,
                sort_by: str, order: SortOrder) -> list[dict]:
    q = select(Asset).options(selectinload(Asset.assigned_employee))
    if category:
        q = q.where(Asset.asset_category == category.value)
    if status:
        q = q.where(Asset.asset_status == status.value)
    if assigned_employee_id is not None:
        if not is_valid_id(assigned_employee_id):
            return []  # no employee can have that id, so nobody holds an asset under it
        q = q.where(Asset.assigned_employee_id == assigned_employee_id)
    if search:
        like = contains_pattern(search)
        q = q.where(or_(Asset.asset_name.ilike(like, escape=ESCAPE), Asset.asset_code.ilike(like, escape=ESCAPE),
                        Asset.serial_number.ilike(like, escape=ESCAPE)))
    column = SORTABLE[sort_by]
    q = q.order_by(desc(column) if order == SortOrder.DESC else asc(column), Asset.id)
    today = dates.today_ist()
    return [to_out(a, today) for a in db.scalars(q).all()]


def get_asset_detail(db: Session, asset_pk: int) -> dict:
    asset = get_asset_or_404(db, asset_pk)
    return to_out(asset, dates.today_ist(), include_history=True)


# ---------------------------------------------------------------- commands
def create_asset(db: Session, payload: AssetCreate) -> dict:
    _ensure_code_unique(db, payload.asset_code)
    _check_dates(payload.purchase_date, payload.warranty_expiry_date)

    if payload.asset_status == AssetStatus.ASSIGNED and payload.assigned_employee_id is None:
        raise validation_error([{"field": "asset_status",
                                 "message": "Choose an employee to create an asset as Assigned"}])
    if payload.assigned_employee_id is not None and payload.asset_status not in (
            None, AssetStatus.AVAILABLE, AssetStatus.ASSIGNED):
        raise validation_error([{"field": "assigned_employee_id",
                                 "message": f"An asset that is '{payload.asset_status.value}' "
                                            "cannot be assigned to an employee"}])

    data = payload.model_dump(exclude={"asset_status", "assigned_employee_id"})
    data["asset_category"] = payload.asset_category.value
    asset = Asset(**data, asset_status=(payload.asset_status or AssetStatus.AVAILABLE).value)
    if asset.asset_status == AssetStatus.ASSIGNED.value:
        asset.asset_status = AssetStatus.AVAILABLE.value  # _assign moves it to Assigned
    db.add(asset)

    if payload.assigned_employee_id is not None:
        employee = get_employee_or_404(db, payload.assigned_employee_id)
        _assign(db, asset, employee)

    db.commit()
    return get_asset_detail(db, asset.id)


def update_asset(db: Session, asset_pk: int, payload: AssetUpdate) -> dict:
    asset = get_asset_or_404(db, asset_pk, lock=True)
    changes = payload.model_dump(exclude_unset=True)
    reject_nulls(changes)  # null clears notes; null for any other field is a 422

    if "asset_code" in changes:
        _ensure_code_unique(db, changes["asset_code"], exclude_pk=asset.id)

    new_status = changes.get("asset_status")
    if new_status is not None and new_status.value != asset.asset_status:
        if new_status == AssetStatus.ASSIGNED:
            raise conflict("Use the Assign action (POST /assets/{id}/assign) to assign an asset",
                           "asset_status")
        if asset.asset_status == AssetStatus.ASSIGNED.value:
            raise conflict(f"Asset {asset.asset_code} is assigned. Unassign it before changing "
                           f"its status to '{new_status.value}'.", "asset_status")

    if "purchase_date" in changes or "warranty_expiry_date" in changes:
        _check_dates(changes.get("purchase_date", asset.purchase_date),
                     changes.get("warranty_expiry_date", asset.warranty_expiry_date))

    for field, value in changes.items():
        setattr(asset, field, value.value if hasattr(value, "value") else value)
    db.commit()
    return get_asset_detail(db, asset.id)


def assign_asset(db: Session, asset_pk: int, employee_pk: int) -> dict:
    asset = get_asset_or_404(db, asset_pk, lock=True)
    employee = get_employee_or_404(db, employee_pk)
    _assign(db, asset, employee)
    db.commit()
    return get_asset_detail(db, asset.id)


def unassign_asset(db: Session, asset_pk: int) -> dict:
    asset = get_asset_or_404(db, asset_pk, lock=True)
    if asset.asset_status != AssetStatus.ASSIGNED.value or asset.assigned_employee_id is None:
        raise conflict(f"Asset {asset.asset_code} is not assigned to anyone", "asset_status")

    open_row = db.scalar(select(AssetAssignment).where(
        AssetAssignment.asset_id == asset.id, AssetAssignment.unassigned_at.is_(None)))
    if open_row is not None:
        open_row.unassigned_at = datetime.now(timezone.utc)

    asset.assigned_employee_id = None
    asset.asset_status = AssetStatus.AVAILABLE.value
    db.commit()
    return get_asset_detail(db, asset.id)
