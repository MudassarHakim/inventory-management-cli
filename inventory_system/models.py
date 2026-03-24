"""Domain models for the inventory system."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class Role(str, Enum):
    """Supported user roles for authorization in CLI operations."""

    ADMIN = "admin"
    READER = "reader"


@dataclass
class Product:
    """Represents a product in inventory."""

    product_id: str
    name: str
    category: str
    price: float
    quantity: int
    supplier: str

    def to_dict(self) -> dict[str, str | float | int]:
        """Convert product to a serializable dictionary."""
        return {
            "product_id": self.product_id,
            "name": self.name,
            "category": self.category,
            "price": self.price,
            "quantity": self.quantity,
            "supplier": self.supplier,
        }

    @classmethod
    def from_dict(cls, data: dict[str, str | float | int]) -> "Product":
        """Create a product from a dictionary payload."""
        return cls(
            product_id=str(data["product_id"]),
            name=str(data["name"]),
            category=str(data["category"]),
            price=float(data["price"]),
            quantity=int(data["quantity"]),
            supplier=str(data["supplier"]),
        )


@dataclass
class TransactionEntry:
    """Represents a transaction log entry for auditability."""

    operation: str
    product_id: str
    details: str
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict[str, str]:
        """Convert transaction entry to a serializable dictionary."""
        return {
            "operation": self.operation,
            "product_id": self.product_id,
            "details": self.details,
            "timestamp": self.timestamp,
        }
