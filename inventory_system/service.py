"""Business logic layer for inventory management operations."""

from __future__ import annotations

import csv
from dataclasses import asdict
from pathlib import Path

from inventory_system.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from inventory_system.models import Product, Role, TransactionEntry
from inventory_system.storage import FileStorage


class InventoryService:
    """Handles inventory CRUD, filtering, reporting, import/export, and auditing."""

    def __init__(self, storage: FileStorage) -> None:
        """Initialize the service with a storage provider."""
        self._storage = storage

    def add_product(self, role: Role, product: Product) -> Product:
        """Add a new product after validation and permission checks."""
        self._require_admin(role)
        self._validate_product(product)

        products = self._storage.load_products()
        if any(item.product_id == product.product_id for item in products):
            raise ValidationError(f"Product with ID '{product.product_id}' already exists.")

        products.append(product)
        self._storage.save_products(products)
        self._log("create", product.product_id, f"Created product '{product.name}'.")
        return product

    def list_products(
        self,
        role: Role,
        category: str | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        low_stock_threshold: int | None = None,
    ) -> list[Product]:
        """Return products filtered by category, price range, and low stock threshold."""
        self._require_reader_or_admin(role)
        products = self._storage.load_products()

        if category is not None:
            products = [item for item in products if item.category.lower() == category.lower()]
        if min_price is not None:
            products = [item for item in products if item.price >= min_price]
        if max_price is not None:
            products = [item for item in products if item.price <= max_price]
        if low_stock_threshold is not None:
            products = [item for item in products if item.quantity <= low_stock_threshold]

        return products

    def search_products(
        self,
        role: Role,
        product_id: str | None = None,
        name: str | None = None,
        category: str | None = None,
    ) -> list[Product]:
        """Search products by ID, partial name, and category."""
        self._require_reader_or_admin(role)
        products = self._storage.load_products()

        if product_id is not None:
            products = [item for item in products if item.product_id == product_id]
        if name is not None:
            normalized = name.lower()
            products = [item for item in products if normalized in item.name.lower()]
        if category is not None:
            products = [item for item in products if item.category.lower() == category.lower()]

        return products

    def update_product(self, role: Role, product_id: str, updates: dict[str, str | int | float]) -> Product:
        """Update an existing product and return the updated entity."""
        self._require_admin(role)
        products = self._storage.load_products()

        target = next((item for item in products if item.product_id == product_id), None)
        if target is None:
            raise NotFoundError(f"Product with ID '{product_id}' was not found.")

        updated = Product(
            product_id=target.product_id,
            name=str(updates.get("name", target.name)),
            category=str(updates.get("category", target.category)),
            price=float(updates.get("price", target.price)),
            quantity=int(updates.get("quantity", target.quantity)),
            supplier=str(updates.get("supplier", target.supplier)),
        )
        self._validate_product(updated)

        new_products = [updated if item.product_id == product_id else item for item in products]
        self._storage.save_products(new_products)
        self._log("update", product_id, f"Updated product '{updated.name}'.")
        return updated

    def delete_product(self, role: Role, product_id: str, confirmed: bool) -> None:
        """Delete a product when explicit confirmation is provided."""
        self._require_admin(role)
        if not confirmed:
            raise ValidationError("Delete confirmation is required.")

        products = self._storage.load_products()
        remaining = [item for item in products if item.product_id != product_id]
        if len(remaining) == len(products):
            raise NotFoundError(f"Product with ID '{product_id}' was not found.")

        self._storage.save_products(remaining)
        self._log("delete", product_id, "Deleted product.")

    def generate_report(self, role: Role) -> dict[str, int | float | dict[str, int]]:
        """Generate inventory summary metrics and category-wise stock."""
        self._require_reader_or_admin(role)
        products = self._storage.load_products()

        total_products = len(products)
        total_units = sum(product.quantity for product in products)
        total_inventory_value = sum(product.quantity * product.price for product in products)

        category_stock: dict[str, int] = {}
        for product in products:
            category_stock[product.category] = category_stock.get(product.category, 0) + product.quantity

        return {
            "total_products": total_products,
            "total_units": total_units,
            "total_inventory_value": round(total_inventory_value, 2),
            "category_stock": category_stock,
        }

    def export_products_to_csv(
        self,
        role: Role,
        output_path: Path,
        category: str | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        low_stock_threshold: int | None = None,
    ) -> int:
        """Export filtered products to CSV and return the number of exported rows."""
        self._require_reader_or_admin(role)
        products = self.list_products(
            role=role,
            category=category,
            min_price=min_price,
            max_price=max_price,
            low_stock_threshold=low_stock_threshold,
        )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8", newline="") as file_obj:
            writer = csv.DictWriter(
                file_obj,
                fieldnames=["product_id", "name", "category", "price", "quantity", "supplier"],
            )
            writer.writeheader()
            for product in products:
                writer.writerow(asdict(product))

        self._log("export", "*", f"Exported {len(products)} products to '{output_path}'.")
        return len(products)

    def import_products_from_csv(self, role: Role, input_path: Path) -> int:
        """Import products from CSV and return count of successfully imported rows."""
        self._require_admin(role)
        if not input_path.exists():
            raise ValidationError(f"Input file does not exist: {input_path}")

        products = self._storage.load_products()
        existing_ids = {item.product_id for item in products}
        imported_count = 0

        with input_path.open("r", encoding="utf-8", newline="") as file_obj:
            reader = csv.DictReader(file_obj)
            for row in reader:
                product = Product.from_dict(
                    {
                        "product_id": row.get("product_id", "").strip(),
                        "name": row.get("name", "").strip(),
                        "category": row.get("category", "").strip(),
                        "price": float(row.get("price", "0")),
                        "quantity": int(row.get("quantity", "0")),
                        "supplier": row.get("supplier", "").strip(),
                    }
                )
                self._validate_product(product)
                if product.product_id in existing_ids:
                    continue

                products.append(product)
                existing_ids.add(product.product_id)
                imported_count += 1

        self._storage.save_products(products)
        self._log("import", "*", f"Imported {imported_count} products from '{input_path}'.")
        return imported_count

    def get_transactions(self, role: Role, limit: int = 20) -> list[dict[str, str]]:
        """Return the most recent transaction entries up to the given limit."""
        self._require_reader_or_admin(role)
        if limit < 1:
            raise ValidationError("Limit must be greater than zero.")
        return self._storage.load_transactions()[-limit:]

    def _validate_product(self, product: Product) -> None:
        """Validate product fields and business constraints."""
        if not product.product_id.strip():
            raise ValidationError("Product ID is required.")
        if not product.name.strip():
            raise ValidationError("Product name is required.")
        if not product.category.strip():
            raise ValidationError("Product category is required.")
        if not product.supplier.strip():
            raise ValidationError("Supplier is required.")
        if product.price < 0:
            raise ValidationError("Price must be non-negative.")
        if product.quantity < 0:
            raise ValidationError("Quantity must be non-negative.")

    def _require_admin(self, role: Role) -> None:
        """Ensure the role has admin privileges."""
        if role != Role.ADMIN:
            raise PermissionDeniedError("This operation requires admin role.")

    def _require_reader_or_admin(self, role: Role) -> None:
        """Ensure the role can perform read operations."""
        if role not in {Role.ADMIN, Role.READER}:
            raise PermissionDeniedError("This operation requires admin or reader role.")

    def _log(self, operation: str, product_id: str, details: str) -> None:
        """Persist an audit transaction entry."""
        self._storage.append_transaction(
            TransactionEntry(operation=operation, product_id=product_id, details=details)
        )
