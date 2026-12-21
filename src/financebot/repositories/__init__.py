"""Data access package."""

from financebot.repositories.json_repository import (
    JsonRepository,
    RepositoryDataError,
)

__all__ = ["JsonRepository", "RepositoryDataError"]
