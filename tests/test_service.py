"""Unit tests for inventory service behaviors."""

from __future__ import annotations

from pathlib import Path

import pytest

from inventory_system.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from inventory_system.models import Product, Role
from inventory_system.service import InventoryService
from inventory_system.storage import FileStorage


@pytest.fixture()
def service(tmp_path: Path) -> InventoryService:
    """Provide a service instance backed by isolated temporary storage."""
    return InventoryService(FileStorage(tmp_path / "data"))


def test_add_product_and_list_products(service: InventoryService) -> None:
    """It should add a product and return it during list operations."""
    service.add_product(
        role=Role.ADMIN,
        product=Product(
            product_id="P001",
            name="Laptop",
            category="Electronics",
            price=1200.0,
            quantity=5,
            supplier="ABC Distributors",
        ),
    )

    products = service.list_products(role=Role.READER)
    assert len(products) == 1
    assert products[0].product_id == "P001"


def test_reader_cannot_add_product(service: InventoryService) -> None:
    """It should deny write access for reader role."""
    with pytest.raises(PermissionDeniedError):
        service.add_product(
            role=Role.READER,
            product=Product(
                product_id="P001",
                name="Laptop",
                category="Electronics",
                price=1200.0,
                quantity=5,
                supplier="ABC Distributors",
            ),
        )


def test_update_and_search_product(service: InventoryService) -> None:
    """It should update product fields and return matching search results."""
    service.add_product(
        role=Role.ADMIN,
        product=Product(
            product_id="P002",
            name="Mouse",
            category="Electronics",
            price=25.0,
            quantity=50,
            supplier="XYZ Supplies",
        ),
    )

    updated = service.update_product(
        role=Role.ADMIN,
        product_id="P002",
        updates={"price": 30.0, "quantity": 45},
    )
    assert updated.price == 30.0
    assert updated.quantity == 45

    results = service.search_products(role=Role.READER, name="mou")
    assert len(results) == 1
    assert results[0].product_id == "P002"


def test_delete_requires_confirmation(service: InventoryService) -> None:
    """It should fail deletion if explicit confirmation is missing."""
    service.add_product(
        role=Role.ADMIN,
        product=Product(
            product_id="P003",
            name="Keyboard",
            category="Electronics",
            price=75.0,
            quantity=10,
            supplier="XYZ Supplies",
        ),
    )

    with pytest.raises(ValidationError):
        service.delete_product(role=Role.ADMIN, product_id="P003", confirmed=False)


def test_delete_product_success(service: InventoryService) -> None:
    """It should delete an existing product with confirmation."""
    service.add_product(
        role=Role.ADMIN,
        product=Product(
            product_id="P004",
            name="Chair",
            category="Furniture",
            price=100.0,
            quantity=20,
            supplier="House Goods",
        ),
    )

    service.delete_product(role=Role.ADMIN, product_id="P004", confirmed=True)
    assert service.search_products(role=Role.READER, product_id="P004") == []


def test_generate_report(service: InventoryService) -> None:
    """It should generate totals and category-wise stock correctly."""
    service.add_product(
        role=Role.ADMIN,
        product=Product(
            product_id="P005",
            name="Desk",
            category="Furniture",
            price=200.0,
            quantity=2,
            supplier="House Goods",
        ),
    )
    service.add_product(
        role=Role.ADMIN,
        product=Product(
            product_id="P006",
            name="Lamp",
            category="Furniture",
            price=50.0,
            quantity=3,
            supplier="House Goods",
        ),
    )

    report = service.generate_report(role=Role.READER)
    assert report["total_products"] == 2
    assert report["total_units"] == 5
    assert report["total_inventory_value"] == 550.0
    assert report["category_stock"] == {"Furniture": 5}


def test_export_and_import_csv(service: InventoryService, tmp_path: Path) -> None:
    """It should export filtered data and import products from CSV."""
    service.add_product(
        role=Role.ADMIN,
        product=Product(
            product_id="P007",
            name="Book",
            category="Stationery",
            price=10.0,
            quantity=100,
            supplier="Paper Inc",
        ),
    )

    export_path = tmp_path / "exports" / "products.csv"
    exported = service.export_products_to_csv(role=Role.READER, output_path=export_path)
    assert exported == 1
    assert export_path.exists()

    imported = service.import_products_from_csv(role=Role.ADMIN, input_path=export_path)
    assert imported == 0


def test_low_stock_filter(service: InventoryService) -> None:
    """It should filter products using the low stock threshold."""
    service.add_product(
        role=Role.ADMIN,
        product=Product(
            product_id="P008",
            name="Cable",
            category="Electronics",
            price=5.0,
            quantity=2,
            supplier="Wire Corp",
        ),
    )
    service.add_product(
        role=Role.ADMIN,
        product=Product(
            product_id="P009",
            name="Charger",
            category="Electronics",
            price=15.0,
            quantity=30,
            supplier="Wire Corp",
        ),
    )

    low_stock = service.list_products(role=Role.READER, low_stock_threshold=5)
    assert len(low_stock) == 1
    assert low_stock[0].product_id == "P008"


def test_update_non_existent_product_raises(service: InventoryService) -> None:
    """It should raise not-found error for unknown product update requests."""
    with pytest.raises(NotFoundError):
        service.update_product(role=Role.ADMIN, product_id="unknown", updates={"price": 1.0})
