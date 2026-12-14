from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import EmploymentStatus
from app.schemas.common import ListResponse
from app.schemas.employee import EmployeeCreate, EmployeeDetail, EmployeeOut, EmployeeUpdate
from app.services import employees as service

router = APIRouter(prefix="/employees", tags=["Employees"])


@router.post("", response_model=EmployeeDetail, status_code=status.HTTP_201_CREATED,
             summary="Create an employee")
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db)):
    return service.create_employee(db, payload)


@router.get("", response_model=ListResponse[EmployeeOut], summary="List employees")
def list_employees(
    department: str | None = Query(None, description="Exact department name, e.g. Engineering"),
    status_: EmploymentStatus | None = Query(None, alias="status"),
    search: str | None = Query(None, description="Matches name, employee ID or email"),
    db: Session = Depends(get_db),
):
    items = service.list_employees(db, department, status_, search)
    return {"items": items, "count": len(items)}


@router.get("/{employee_id}", response_model=EmployeeDetail,
            summary="Get one employee with the assets currently assigned to them")
def get_employee(employee_id: int, db: Session = Depends(get_db)):
    return service.get_employee_detail(db, employee_id)


@router.patch("/{employee_id}", response_model=EmployeeDetail, summary="Update employee details")
def update_employee(employee_id: int, payload: EmployeeUpdate, db: Session = Depends(get_db)):
    return service.update_employee(db, employee_id, payload)
