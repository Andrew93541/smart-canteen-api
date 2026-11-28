"""Domain exceptions mapped to HTTP status codes at the FastAPI boundary."""


class CanteenDomainError(Exception):
    """Base class for business and domain errors."""


class ResourceNotFoundError(CanteenDomainError):
    """Raised when a requested menu item or order does not exist (HTTP 404)."""


class ResourceConflictError(CanteenDomainError):
    """Raised on duplicate identifiers or conflicting state (HTTP 409)."""


class BusinessRuleError(CanteenDomainError):
    """Raised when an operation violates canteen business rules (HTTP 400)."""
