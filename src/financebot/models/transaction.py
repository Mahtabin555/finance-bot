"""Validated transaction data model."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


TransactionType = Literal[
    "expense",
    "income",
    "refund",
    "transfer",
    "adjustment",
]


class Transaction(BaseModel):
    """A single mock transaction record."""

    model_config = ConfigDict(extra="forbid")

    date: date
    category: str = Field(min_length=1)
    amount: Decimal = Field(ge=0)
    transaction_type: TransactionType = "expense"

    @field_validator("category")
    @classmethod
    def category_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("category must not be blank")
        return normalized
