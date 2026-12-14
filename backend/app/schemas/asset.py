from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.enums import AssetCategory, AssetStatus
from app.schemas.common import InputModel, Money, NotesText, ORMModel, Text
from app.schemas.employee import EmployeeBrief


class AssetCreate(InputModel):
    asset_code: Text(30) = Field(description="The human-readable Asset ID, e.g. AST-LAP-010. Must be unique.")
    asset_name: Text(120)
    asset_category: AssetCategory
    brand: Text(60)
    model: Text(80)
    serial_number: Text(80)
    purchase_date: date
    purchase_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    warranty_expiry_date: date
    # Optional. Defaults to Available. 'Assigned' is set automatically when
    # assigned_employee_id is given, so it cannot be chosen directly.
    asset_status: AssetStatus | None = None
    assigned_employee_id: int | None = None
    notes: NotesText | None = None


class AssetUpdate(InputModel):
    """PATCH body. Assignment is changed through /assign and /unassign, not here."""

    asset_code: Text(30) | None = None
    asset_name: Text(120) | None = None
    asset_category: AssetCategory | None = None
    brand: Text(60) | None = None
    model: Text(80) | None = None
    serial_number: Text(80) | None = None
    purchase_date: date | None = None
    purchase_price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    warranty_expiry_date: date | None = None
    asset_status: AssetStatus | None = None
    notes: NotesText | None = None


class AssignRequest(BaseModel):
    employee_id: int = Field(description="Database id of the employee (employees.id), not the EMP code.")


class AssignmentOut(ORMModel):
    id: int
    employee: EmployeeBrief
    assigned_at: datetime
    unassigned_at: datetime | None


class AssetOut(ORMModel):
    id: int
    asset_code: str
    asset_name: str
    asset_category: AssetCategory
    brand: str
    model: str
    serial_number: str
    purchase_date: date
    purchase_price: Money
    warranty_expiry_date: date
    asset_status: AssetStatus
    assigned_employee_id: int | None
    assigned_employee: EmployeeBrief | None
    notes: str | None
    # computed, IST-based
    warranty_days_left: int
    warranty_expiring_soon: bool
    created_at: datetime
    updated_at: datetime


class AssetDetail(AssetOut):
    assignment_history: list[AssignmentOut] = []
