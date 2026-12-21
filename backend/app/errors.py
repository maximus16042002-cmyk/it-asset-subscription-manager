"""One error format for the whole API.

Every error response looks like:

    {
      "error": {
        "code": "VALIDATION_ERROR",
        "message": "Human readable summary",
        "details": [{"field": "purchase_price", "message": "must be greater than 0"}]
      }
    }

Status codes used:
    400 BAD_REQUEST        malformed request that is not a field problem
    401 UNAUTHORIZED       not signed in, or the login token is invalid/expired
    403 FORBIDDEN          signed in, but the role is not allowed to do this
    404 NOT_FOUND          id does not exist
    409 CONFLICT           duplicate value, or action not allowed in the current state
                           (e.g. assigning a retired asset)
    422 VALIDATION_ERROR   a field value or field combination is invalid
"""
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    """Raised by the service layer; turned into a JSON error response."""

    def __init__(self, status_code: int, code: str, message: str, details: list[dict] | None = None,
                 headers: dict[str, str] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []
        self.headers = headers


# Largest value a PostgreSQL INTEGER / SERIAL column can hold.
MAX_DB_INT = 2_147_483_647


def not_found(entity: str, entity_id: int) -> AppError:
    return AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", f"{entity} with id {entity_id} was not found")


def is_valid_id(entity_id: int) -> bool:
    """Ids are positive and fit in an INTEGER column. Anything else cannot exist,
    so callers answer 404 without sending an out-of-range number to the database."""
    return 1 <= entity_id <= MAX_DB_INT


def reject_nulls(changes: dict, nullable: tuple[str, ...] = ("notes",)) -> None:
    """PATCH rule: `null` clears a nullable field (e.g. notes) but is an error for
    required fields like asset_name, instead of being silently ignored."""
    bad = [{"field": f, "message": "cannot be empty"} for f, v in changes.items() if v is None and f not in nullable]
    if bad:
        raise validation_error(bad)


def unauthorized(message: str = "Please sign in") -> AppError:
    return AppError(status.HTTP_401_UNAUTHORIZED, "UNAUTHORIZED", message, headers={"WWW-Authenticate": "Bearer"})


def forbidden(message: str = "Your role is not allowed to do this") -> AppError:
    return AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", message)


def conflict(message: str, field: str | None = None) -> AppError:
    details = [{"field": field, "message": message}] if field else []
    return AppError(status.HTTP_409_CONFLICT, "CONFLICT", message, details)


def validation_error(details: list[dict]) -> AppError:
    summary = "; ".join(f"{d['field']}: {d['message']}" for d in details)
    return AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, "VALIDATION_ERROR", summary, details)


def _body(code: str, message: str, details: list | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or []}}


def _friendly_pydantic_message(err: dict) -> str:
    kind = err.get("type", "")
    ctx = err.get("ctx") or {}
    if kind == "missing":
        return "is required"
    if kind == "json_invalid":
        return "is not valid JSON"
    if kind in ("less_than_equal", "less_than"):
        return f"must be {ctx.get('le', ctx.get('lt'))} or less"
    if kind == "extra_forbidden":
        return "is not a field that can be set here"
    if kind == "greater_than":
        return f"must be greater than {ctx.get('gt')}"
    if kind == "greater_than_equal":
        return f"must be {ctx.get('ge')} or more"
    if kind == "enum":
        return f"must be one of: {ctx.get('expected')}"
    if kind == "string_too_short":
        return "cannot be empty"
    # pydantic messages for custom validators start with "Value error, "
    return err.get("msg", "is invalid").removeprefix("Value error, ")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=_body(exc.code, exc.message, exc.details),
                            headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError):
        details = []
        for err in exc.errors():
            # loc looks like ("body", "purchase_price") or ("query", "status")
            loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
            field = "body" if err.get("type") == "json_invalid" else ".".join(loc) or "request"
            details.append({"field": field, "message": _friendly_pydantic_message(err)})
        summary = "; ".join(f"{d['field']}: {d['message']}" for d in details)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_body("VALIDATION_ERROR", summary or "Invalid request", details),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, exc: StarletteHTTPException):
        code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
        return JSONResponse(status_code=exc.status_code, content=_body(code, str(exc.detail)))

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(_: Request, exc: IntegrityError):
        # Safety net: the services check rules first, so this only fires on a
        # race (two requests creating the same Asset ID at the same moment).
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_body("CONFLICT", "The change conflicts with existing data (database constraint).",
                          [{"field": "database", "message": str(exc.orig).splitlines()[0]}]),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception):
        # Last resort: even a bug returns the usual JSON shape instead of a plain-text 500.
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_body("INTERNAL_ERROR", "Something went wrong on the server. Please try again."),
        )
