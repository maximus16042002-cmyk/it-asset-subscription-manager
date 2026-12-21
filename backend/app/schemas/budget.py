from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import InputModel, Money, NotesText, Percent

BudgetStatus = Literal["No budget set", "Under budget", "Near limit", "Over budget"]


class BudgetSet(InputModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2, description="Budget for the month in INR")
    notes: NotesText | None = None


class BudgetOut(BaseModel):
    month: str  # "YYYY-MM"
    amount: Money
    notes: str | None
    updated_at: datetime


class CategorySpend(BaseModel):
    category: str
    amount: Money


class MonthPoint(BaseModel):
    month: str
    budget: Money | None
    asset_purchases: Money
    subscription_spend: Money
    total_spend: Money


class BudgetReport(BaseModel):
    month: str
    month_start: date
    budget: Money | None
    budget_notes: str | None
    subscription_spend: Money = Field(description="Monthly equivalent of currently Active subscriptions")
    asset_purchases: Money = Field(description="Purchase price of assets bought in this month")
    asset_purchase_count: int
    total_spend: Money
    remaining: Money | None = Field(description="budget - total_spend (negative = over budget)")
    used_pct: Percent | None
    status: BudgetStatus
    spend_by_category: list[CategorySpend]
    history: list[MonthPoint] = Field(description="This month and the 5 before it, oldest first")
    basis_note: str


class Recommendation(BaseModel):
    type: Literal["cancel_unused", "reduce_licenses", "review_before_renewal", "consolidate", "annual_billing"]
    severity: Literal["high", "medium", "low"]
    title: str
    detail: str
    subscription_ids: list[int]
    estimated_monthly_saving: Money | None = Field(
        description="Only for rules where the saving can be worked out from our own data; null otherwise")


class RecommendationsResponse(BaseModel):
    items: list[Recommendation]
    count: int
    total_estimated_monthly_saving: Money
    total_estimated_annual_saving: Money
