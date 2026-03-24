"""Custom exceptions for inventory business logic."""


class InventoryError(Exception):
    """Base exception for inventory-related failures."""


class ValidationError(InventoryError):
    """Raised when input validation fails."""


class NotFoundError(InventoryError):
    """Raised when a product is not found."""


class PermissionDeniedError(InventoryError):
    """Raised when a role is not authorized to perform an operation."""
