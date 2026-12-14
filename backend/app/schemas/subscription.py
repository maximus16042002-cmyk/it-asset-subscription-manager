from datetime import date, datetime
from decimal import Decimal

from pydantic import Field

from app.enums import BillingCycle, SubscriptionCategory, SubscriptionStatus
from app.schemas.common import InputModel, Money, NotesText, ORMModel, Percent, Text


class SubscriptionCreate(InputModel):
    subscription_name: Text(120)
    service_provider: Text(100)
    subscription_category: SubscriptionCategory
    subscription_cost: Decimal = Field(gt=0, max_digits=12, decimal_places=2, description="INR per billing cycle")
    billing_cycle: BillingCycle
    subscription_start_date: date
    next_renewal_date: date
    total_licenses: int = Field(gt=0, le=1_000_000)
    used_licenses: int = Field(default=0, ge=0, le=1_000_000)
    subscription_status: SubscriptionStatus = SubscriptionStatus.ACTIVE
    auto_renewal: bool = False
    notes: NotesText | None = None


class SubscriptionUpdate(InputModel):
    """PATCH body: send only the fields you want to change."""

    subscription_name: Text(120) | None = None
    service_provider: Text(100) | None = None
    subscription_category: SubscriptionCategory | None = None
    subscription_cost: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    billing_cycle: BillingCycle | None = None
    subscription_start_date: date | None = None
    next_renewal_date: date | None = None
    total_licenses: int | None = Field(default=None, gt=0, le=1_000_000)
    used_licenses: int | None = Field(default=None, ge=0, le=1_000_000)
    subscription_status: SubscriptionStatus | None = None
    auto_renewal: bool | None = None
    notes: NotesText | None = None


class RenewalOut(ORMModel):
    id: int
    previous_renewal_date: date
    new_renewal_date: date
    billing_cycle: BillingCycle
    cost_at_renewal: Money
    renewed_at: datetime


class SubscriptionOut(ORMModel):
    id: int
    subscription_name: str
    service_provider: str
    subscription_category: SubscriptionCategory
    subscription_cost: Money
    billing_cycle: BillingCycle
    subscription_start_date: date
    next_renewal_date: date
    total_licenses: int
    used_licenses: int
    subscription_status: SubscriptionStatus
    auto_renewal: bool
    notes: str | None
    # computed from the row above (see services/finance.py)
    monthly_equivalent_cost: Money
    annual_equivalent_cost: Money
    unused_licenses: int
    license_utilization_pct: Percent
    low_utilization: bool
    unused_license_monthly_cost: Money
    days_until_renewal: int
    counts_toward_expenses: bool
    created_at: datetime
    updated_at: datetime


class SubscriptionDetail(SubscriptionOut):
    renewal_history: list[RenewalOut] = []


class RenewResponse(ORMModel):
    message: str
    renewal: RenewalOut
    subscription: SubscriptionDetail
