from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import ADMIN, LOGIN
from app.errors import validation_error
from app.schemas.budget import BudgetOut, BudgetReport, BudgetSet
from app.schemas.common import ListResponse
from app.services import budget as service
from app.services import dates

router = APIRouter(prefix="/budget", tags=["Budget"], dependencies=LOGIN)

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"
MonthStr = Annotated[str, Path(pattern=MONTH_PATTERN, description="Month as YYYY-MM, e.g. 2026-12")]


def _parse_month(value: str | None) -> date:
    if value is None:
        return service.first_of_month(dates.today_ist())
    year, month = int(value[:4]), int(value[5:7])
    if not 2000 <= year <= 2100:
        raise validation_error([{"field": "month", "message": "year must be between 2000 and 2100"}])
    return date(year, month, 1)


@router.get("", response_model=BudgetReport,
            summary="Budget vs spend for a month (default: the current month in IST), with 6-month history")
def budget_report(
    month: str | None = Query(None, pattern=MONTH_PATTERN, description="YYYY-MM; default is this month"),
    db: Session = Depends(get_db),
):
    return service.report(db, _parse_month(month))


@router.get("/months", response_model=ListResponse[BudgetOut], summary="Every month that has a budget set")
def list_budgets(db: Session = Depends(get_db)):
    items = service.list_budgets(db)
    return {"items": items, "count": len(items)}


@router.put("/{month}", response_model=BudgetOut, dependencies=ADMIN,
            summary="Set (or replace) the technology budget for a month")
def set_budget(month: MonthStr, payload: BudgetSet, db: Session = Depends(get_db)):
    return service.set_budget(db, _parse_month(month), payload)
