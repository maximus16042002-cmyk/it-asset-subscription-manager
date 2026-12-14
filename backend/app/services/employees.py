"""Employee business logic."""
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.enums import EmploymentStatus
from app.errors import conflict, is_valid_id, not_found, reject_nulls
from app.models import Asset, Employee
from app.schemas.employee import EmployeeCreate, EmployeeUpdate
from app.services.search import ESCAPE, contains_pattern


def get_employee_or_404(db: Session, employee_pk: int) -> Employee:
    if not is_valid_id(employee_pk):
        raise not_found("Employee", employee_pk)
    employee = db.get(Employee, employee_pk)
    if employee is None:
        raise not_found("Employee", employee_pk)
    return employee


def _ensure_unique(db: Session, employee_code: str | None, email: str | None, exclude_pk: int | None = None):
    """Friendly 409 before the database UNIQUE constraint would fire."""
    if employee_code:
        q = select(Employee.id).where(func.upper(Employee.employee_id) == employee_code.upper())
        if exclude_pk:
            q = q.where(Employee.id != exclude_pk)
        if db.scalar(q):
            raise conflict(f"Employee ID '{employee_code}' is already in use", "employee_id")
    if email:
        q = select(Employee.id).where(Employee.email == email.lower())
        if exclude_pk:
            q = q.where(Employee.id != exclude_pk)
        if db.scalar(q):
            raise conflict(f"Email '{email}' is already in use", "email")


def _asset_counts(db: Session, employee_pks: list[int]) -> dict[int, int]:
    if not employee_pks:
        return {}
    rows = db.execute(
        select(Asset.assigned_employee_id, func.count())
        .where(Asset.assigned_employee_id.in_(employee_pks))
        .group_by(Asset.assigned_employee_id)
    ).all()
    return dict(rows)


def to_out(employee: Employee, asset_count: int, include_assets: bool = False) -> dict:
    data = {
        "id": employee.id,
        "employee_id": employee.employee_id,
        "employee_name": employee.employee_name,
        "email": employee.email,
        "department": employee.department,
        "employment_status": employee.employment_status,
        "assigned_asset_count": asset_count,
        "created_at": employee.created_at,
        "updated_at": employee.updated_at,
    }
    if include_assets:
        data["assigned_assets"] = sorted(employee.assets, key=lambda a: a.asset_code)
    return data


def list_employees(db: Session, department: str | None, status: EmploymentStatus | None,
                   search: str | None) -> list[dict]:
    q = select(Employee)
    if department:
        q = q.where(Employee.department == department)
    if status:
        q = q.where(Employee.employment_status == status.value)
    if search:
        like = contains_pattern(search)
        q = q.where(or_(Employee.employee_name.ilike(like, escape=ESCAPE), Employee.employee_id.ilike(like, escape=ESCAPE),
                        Employee.email.ilike(like, escape=ESCAPE)))
    employees = db.scalars(q.order_by(Employee.employee_id)).all()
    counts = _asset_counts(db, [e.id for e in employees])
    return [to_out(e, counts.get(e.id, 0)) for e in employees]


def get_employee_detail(db: Session, employee_pk: int) -> dict:
    employee = get_employee_or_404(db, employee_pk)
    return to_out(employee, len(employee.assets), include_assets=True)


def create_employee(db: Session, payload: EmployeeCreate) -> dict:
    _ensure_unique(db, payload.employee_id, payload.email)
    data = payload.model_dump()
    data["employment_status"] = payload.employment_status.value
    employee = Employee(**data)
    db.add(employee)
    db.commit()
    return get_employee_detail(db, employee.id)


def update_employee(db: Session, employee_pk: int, payload: EmployeeUpdate) -> dict:
    employee = get_employee_or_404(db, employee_pk)
    changes = payload.model_dump(exclude_unset=True)
    reject_nulls(changes, nullable=())  # every employee field is required
    _ensure_unique(db, changes.get("employee_id"), changes.get("email"), exclude_pk=employee.id)
    for field, value in changes.items():
        setattr(employee, field, value.value if hasattr(value, "value") else value)
    # Note: making an employee Inactive does NOT take back assets they hold;
    # it only stops new assignments. The UI warns when this happens.
    db.commit()
    return get_employee_detail(db, employee.id)


def list_departments(db: Session) -> list[str]:
    return list(db.scalars(select(Employee.department).distinct().order_by(Employee.department)))
