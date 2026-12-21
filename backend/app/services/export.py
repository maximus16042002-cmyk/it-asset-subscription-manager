"""CSV export of the list pages (bonus feature).

Each export uses the same service function as the list endpoint, so the
CSV always contains exactly the rows the user sees with the same filters.
Money is written with 2 decimal places, dates as YYYY-MM-DD.
"""
import csv
import io
from collections.abc import Callable, Iterable
from datetime import date
from decimal import Decimal

from fastapi.responses import Response

from app.services.finance import money

Column = tuple[str, Callable[[dict], object]]

# A cell starting with one of these is treated as a formula by Excel/Sheets.
# Text like "=HYPERLINK(...)" typed into a notes field must not run when the
# CSV is opened, so such cells get a leading apostrophe (OWASP "CSV injection").
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _cell(value: object) -> object:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, Decimal):
        return f"{money(value):.2f}"
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str) and value.startswith(_FORMULA_START):
        return "'" + value
    return value


def to_csv(rows: Iterable[dict], columns: list[Column]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow([header for header, _ in columns])
    for row in rows:
        writer.writerow([_cell(get(row)) for _, get in columns])
    return buf.getvalue()


def csv_response(content: str, name: str, today: date) -> Response:
    # The UTF-8 byte order mark makes Excel read the file as UTF-8 (names with accents, ₹ in notes).
    return Response(
        content="\ufeff" + content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}-{today.isoformat()}.csv"'},
    )


def _holder(row: dict, attr: str) -> str:
    emp = row.get("assigned_employee")
    return getattr(emp, attr) if emp is not None else ""


ASSET_COLUMNS: list[Column] = [
    ("Asset ID", lambda r: r["asset_code"]),
    ("Asset Name", lambda r: r["asset_name"]),
    ("Category", lambda r: r["asset_category"]),
    ("Brand", lambda r: r["brand"]),
    ("Model", lambda r: r["model"]),
    ("Serial Number", lambda r: r["serial_number"]),
    ("Purchase Date", lambda r: r["purchase_date"]),
    ("Purchase Price (INR)", lambda r: r["purchase_price"]),
    ("Warranty Expiry", lambda r: r["warranty_expiry_date"]),
    ("Warranty Days Left", lambda r: r["warranty_days_left"]),
    ("Status", lambda r: r["asset_status"]),
    ("Assigned Employee ID", lambda r: _holder(r, "employee_id")),
    ("Assigned Employee", lambda r: _holder(r, "employee_name")),
    ("Notes", lambda r: r["notes"]),
]

SUBSCRIPTION_COLUMNS: list[Column] = [
    ("Subscription", lambda r: r["subscription_name"]),
    ("Provider", lambda r: r["service_provider"]),
    ("Category", lambda r: r["subscription_category"]),
    ("Cost (INR)", lambda r: r["subscription_cost"]),
    ("Billing Cycle", lambda r: r["billing_cycle"]),
    ("Monthly Equivalent (INR)", lambda r: r["monthly_equivalent_cost"]),
    ("Annual Equivalent (INR)", lambda r: r["annual_equivalent_cost"]),
    ("Start Date", lambda r: r["subscription_start_date"]),
    ("Next Renewal", lambda r: r["next_renewal_date"]),
    ("Total Licenses", lambda r: r["total_licenses"]),
    ("Used Licenses", lambda r: r["used_licenses"]),
    ("Utilization %", lambda r: f"{r['license_utilization_pct']:.1f}"),
    ("Status", lambda r: r["subscription_status"]),
    ("Auto Renewal", lambda r: r["auto_renewal"]),
    ("Notes", lambda r: r["notes"]),
]

EMPLOYEE_COLUMNS: list[Column] = [
    ("Employee ID", lambda r: r["employee_id"]),
    ("Name", lambda r: r["employee_name"]),
    ("Email", lambda r: r["email"]),
    ("Department", lambda r: r["department"]),
    ("Status", lambda r: r["employment_status"]),
    ("Assets Assigned", lambda r: r["assigned_asset_count"]),
]
