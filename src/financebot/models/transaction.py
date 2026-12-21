"""Validated transaction data model."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class Transaction(BaseModel):
    """A single mock transaction record."""

    model_config = ConfigDict(extra="forbid")

    date: date
    category: str = Field(min_length=1)
    amount: Decimal = Field(ge=0)
