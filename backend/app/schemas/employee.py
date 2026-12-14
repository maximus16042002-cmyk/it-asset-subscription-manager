from datetime import date, datetime

from pydantic import EmailStr, field_validator

from app.enums import AssetCategory, AssetStatus, EmploymentStatus
from app.schemas.common import InputModel, Money, ORMModel, Text


class EmployeeCreate(InputModel):
    employee_id: Text(20)
    employee_name: Text(100)
    email: EmailStr
    department: Text(60)
    employment_status: EmploymentStatus = EmploymentStatus.ACTIVE

    @field_validator("employee_id")
    @classmethod
    def employee_id_upper(cls, v: str) -> str:
        return v.upper()

    @field_validator("email")
    @classmethod
    def email_lower(cls, v: str) -> str:
        return v.lower()


class EmployeeUpdate(InputModel):
    """PATCH body: send only the fields you want to change."""

    employee_id: Text(20) | None = None
    employee_name: Text(100) | None = None
    email: EmailStr | None = None
    department: Text(60) | None = None
    employment_status: EmploymentStatus | None = None

    @field_validator("employee_id")
    @classmethod
    def employee_id_upper(cls, v: str | None) -> str | None:
        return v.upper() if v else v

    @field_validator("email")
    @classmethod
    def email_lower(cls, v: str | None) -> str | None:
        return v.lower() if v else v


class EmployeeBrief(ORMModel):
    """Small employee object embedded in asset responses."""

    id: int
    employee_id: str
    employee_name: str
    department: str
    employment_status: EmploymentStatus


class EmployeeAssetBrief(ORMModel):
    id: int
    asset_code: str
    asset_name: str
    asset_category: AssetCategory
    asset_status: AssetStatus
    purchase_price: Money
    warranty_expiry_date: date


class EmployeeOut(ORMModel):
    id: int
    employee_id: str
    employee_name: str
    email: str
    department: str
    employment_status: EmploymentStatus
    assigned_asset_count: int = 0
    created_at: datetime
    updated_at: datetime


class EmployeeDetail(EmployeeOut):
    assigned_assets: list[EmployeeAssetBrief] = []
