"""Explicit domain exceptions for the persistence service layer."""

from app.market_data.calendar import (
    CalendarConcurrencyError,
    CalendarCoverageError,
    CalendarDomainError,
    RegistryNoActiveVersionError,
    RegistryUnavailableError,
    SessionWindowUnverifiedError,
    SyntheticCalendarIsolationError,
    UnverifiedCalendarHorizonError,
)


class PersistenceError(Exception):
    """Base error for persistence and transaction integrity violations."""


class LiveAccountForbiddenError(PersistenceError):
    """Raised whenever an operation attempts to create or route a non-paper account."""


class DuplicateSignalError(PersistenceError):
    """Raised when an identical strategy signal already exists."""


class DuplicateOrderError(PersistenceError):
    """Raised when an account attempts to submit a duplicate idempotent order."""


class DemoAccountProtectionError(PersistenceError):
    """Raised when a destructive demo operation lacks confirmation or targets a user account."""


class ProvenanceMismatchError(PersistenceError):
    """Raised when synthetic sample data is mixed with real/historical instrument provenance."""


class InsufficientCashError(PersistenceError):
    """Raised when a paper account lacks sufficient cash for an execution debit."""


__all__ = [
    "CalendarConcurrencyError",
    "CalendarCoverageError",
    "CalendarDomainError",
    "DemoAccountProtectionError",
    "DuplicateOrderError",
    "DuplicateSignalError",
    "InsufficientCashError",
    "LiveAccountForbiddenError",
    "PersistenceError",
    "ProvenanceMismatchError",
    "RegistryNoActiveVersionError",
    "RegistryUnavailableError",
    "SessionWindowUnverifiedError",
    "SyntheticCalendarIsolationError",
    "UnverifiedCalendarHorizonError",
]
