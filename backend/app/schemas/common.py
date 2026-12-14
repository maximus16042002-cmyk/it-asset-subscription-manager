"""Shared schema pieces."""
from decimal import Decimal
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, PlainSerializer, StringConstraints

from app.services.finance import money

# Money values are calculated as exact Decimals and sent to the client as
# JSON numbers rounded to 2 decimal places (e.g. 2000.0, 124.92).
Money = Annotated[Decimal, PlainSerializer(lambda v: float(money(v)), return_type=float)]
Percent = Annotated[Decimal, PlainSerializer(lambda v: float(round(v, 1)), return_type=float)]

# Text input: surrounding spaces are stripped and empty strings rejected.
def Text(max_length: int):  # noqa: N802 - reads like a type in the schemas
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)]


NotesText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]

T = TypeVar("T")


class ListResponse(BaseModel, Generic[T]):
    """Every list endpoint returns {"items": [...], "count": n}."""

    items: list[T]
    count: int


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class InputModel(BaseModel):
    # Unknown fields are rejected so typos do not get silently ignored.
    model_config = ConfigDict(extra="forbid")
