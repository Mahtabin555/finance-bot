"""Errors raised by repository operations."""


class RepositoryError(Exception):
    """Base class for expected repository operation failures."""


class DuplicateTransactionError(RepositoryError):
    """Raised when a transaction ID already exists for the user."""


class TransactionNotFoundError(RepositoryError):
    """Raised when a transaction is not owned by the requested user."""


class StaleTransactionError(RepositoryError):
    """Raised when a transaction changed since it was read."""


class NonEmptyDatabaseError(RepositoryError):
    """Raised when an import targets a database that already has records."""
