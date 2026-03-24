"""File-based persistence layer for inventory data and transaction logs."""

from __future__ import annotations

import json
from pathlib import Path

from inventory_system.models import Product, TransactionEntry


class FileStorage:
    """Provides JSON-backed persistence for products and transactions."""

    def __init__(self, base_dir: Path) -> None:
        """Initialize storage with a base directory for data files."""
        self._base_dir = base_dir
        self._products_file = self._base_dir / "products.json"
        self._transactions_file = self._base_dir / "transactions.json"
        self._base_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_files_exist()

    def _ensure_files_exist(self) -> None:
        """Create data files if they are missing."""
        if not self._products_file.exists():
            self._products_file.write_text("[]", encoding="utf-8")
        if not self._transactions_file.exists():
            self._transactions_file.write_text("[]", encoding="utf-8")

    def load_products(self) -> list[Product]:
        """Load all products from storage."""
        raw_items = json.loads(self._products_file.read_text(encoding="utf-8"))
        return [Product.from_dict(item) for item in raw_items]

    def save_products(self, products: list[Product]) -> None:
        """Persist all products atomically to storage."""
        payload = [product.to_dict() for product in products]
        self._atomic_write_json(self._products_file, payload)

    def append_transaction(self, entry: TransactionEntry) -> None:
        """Append a transaction entry and persist it atomically."""
        existing = json.loads(self._transactions_file.read_text(encoding="utf-8"))
        existing.append(entry.to_dict())
        self._atomic_write_json(self._transactions_file, existing)

    def load_transactions(self) -> list[dict[str, str]]:
        """Load all transaction entries."""
        return json.loads(self._transactions_file.read_text(encoding="utf-8"))

    @staticmethod
    def _atomic_write_json(target_file: Path, payload: list[dict[str, str | float | int]]) -> None:
        """Write JSON payload atomically using a temporary file and rename."""
        tmp_file = target_file.with_suffix(f"{target_file.suffix}.tmp")
        tmp_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp_file.replace(target_file)
