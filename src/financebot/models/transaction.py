"""Validated transaction data model."""

from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


TransactionType = Literal[
    "expense",
    "income",
    "refund",
    "transfer",
    "adjustment",
]


class Transaction(BaseModel):
    """A validated transaction record with a stable identity and version."""

    model_config = ConfigDict(extra="forbid")

    date: date
    category: str = Field(min_length=1)
    amount: Decimal = Field(ge=0)
    transaction_type: TransactionType = "expense"
    id: UUID = Field(default_factory=uuid4)
    version: int = Field(default=1, ge=1)

    @field_validator("category")
    @classmethod
    def category_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("category must not be blank")
        return normalized

    @field_validator("amount")
    @classmethod
    def amount_must_be_finite(cls, amount: Decimal) -> Decimal:
        if not amount.is_finite():
            raise ValueError("amount must be finite")
        return amount
