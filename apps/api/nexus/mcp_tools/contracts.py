from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

ServerName = Literal["database", "knowledge", "business"]
Status = Literal[
    "ok",
    "no_evidence",
    "denied",
    "invalid_arguments",
    "tool_failed",
    "invalid_result",
    "timeout",
    "unavailable",
]


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SalesRow(Row):
    month: date
    orders: int
    gross_cents: int


class PassageRow(Row):
    document: str
    document_id: UUID
    passage: int
    location: str
    excerpt: str


class InventoryRow(Row):
    warehouse: str
    tracked_products: int
    out_of_stock_products: int
    on_hand_units: int


class Outcome(BaseModel):
    model_config = ConfigDict(extra="forbid")
    call_id: UUID
    status: Status
    rows: list[dict[str, object]]
