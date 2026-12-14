from datetime import date

from pydantic import BaseModel

from app.schemas.common import Money


class DashboardSummary(BaseModel):
    as_of_date: date
    timezone: str
    total_assets: int
    assigned_assets: int
    available_assets: int
    under_maintenance_assets: int
    retired_assets: int
    total_asset_purchase_value: Money
    active_subscriptions: int
    monthly_subscription_expense: Money
    annual_subscription_expense: Money
    subscriptions_renewing_30_days: int
    warranties_expiring_30_days: int
    total_unused_licenses: int
    monthly_unused_license_cost: Money
    low_utilization_subscriptions: int


class CategoryExpense(BaseModel):
    category: str
    monthly_equivalent: Money
    annual_equivalent: Money
    subscription_count: int


class ProviderExpense(BaseModel):
    service_provider: str
    monthly_equivalent: Money
    annual_equivalent: Money
    subscription_count: int


class ExpensesResponse(BaseModel):
    currency: str
    total_monthly_equivalent: Money
    total_annual_equivalent: Money
    by_category: list[CategoryExpense]
    by_provider: list[ProviderExpense]


class CategoryCount(BaseModel):
    category: str
    count: int
    purchase_value: Money


class StatusCount(BaseModel):
    status: str
    count: int


class AssetDistribution(BaseModel):
    by_category: list[CategoryCount]
    by_status: list[StatusCount]
