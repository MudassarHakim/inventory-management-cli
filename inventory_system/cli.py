"""Command-line interface for the inventory management system."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from inventory_system.exceptions import InventoryError
from inventory_system.models import Product, Role
from inventory_system.service import InventoryService
from inventory_system.storage import FileStorage


def build_parser() -> argparse.ArgumentParser:
    """Build and return the CLI argument parser."""
    parser = argparse.ArgumentParser(description="Inventory management CLI")
    parser.add_argument("--role", required=True, choices=[Role.ADMIN.value, Role.READER.value])
    parser.add_argument("--data-dir", default="./data", help="Directory for JSON data files")

    subparsers = parser.add_subparsers(dest="command", required=True)

    add_cmd = subparsers.add_parser("add", help="Add a new product")
    _add_product_fields(add_cmd)

    list_cmd = subparsers.add_parser("list", help="List products with optional filters")
    _add_filter_fields(list_cmd)

    search_cmd = subparsers.add_parser("search", help="Search products by id/name/category")
    search_cmd.add_argument("--product-id")
    search_cmd.add_argument("--name")
    search_cmd.add_argument("--category")

    update_cmd = subparsers.add_parser("update", help="Update a product")
    update_cmd.add_argument("--product-id", required=True)
    update_cmd.add_argument("--name")
    update_cmd.add_argument("--category")
    update_cmd.add_argument("--price", type=float)
    update_cmd.add_argument("--quantity", type=int)
    update_cmd.add_argument("--supplier")

    delete_cmd = subparsers.add_parser("delete", help="Delete a product")
    delete_cmd.add_argument("--product-id", required=True)
    delete_cmd.add_argument("--confirm", action="store_true")

    subparsers.add_parser("report", help="Generate summary report")

    export_cmd = subparsers.add_parser("export", help="Export products to CSV")
    export_cmd.add_argument("--output", required=True)
    _add_filter_fields(export_cmd)

    import_cmd = subparsers.add_parser("import", help="Import products from CSV")
    import_cmd.add_argument("--input", required=True)

    logs_cmd = subparsers.add_parser("logs", help="Show transaction logs")
    logs_cmd.add_argument("--limit", type=int, default=20)

    return parser


def _add_product_fields(parser: argparse.ArgumentParser) -> None:
    """Add common product fields used during creation."""
    parser.add_argument("--product-id", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--category", required=True)
    parser.add_argument("--price", required=True, type=float)
    parser.add_argument("--quantity", required=True, type=int)
    parser.add_argument("--supplier", required=True)


def _add_filter_fields(parser: argparse.ArgumentParser) -> None:
    """Add filtering fields for list and export operations."""
    parser.add_argument("--category")
    parser.add_argument("--min-price", type=float)
    parser.add_argument("--max-price", type=float)
    parser.add_argument("--low-stock-threshold", type=int)


def main() -> None:
    """Entry point for the inventory CLI."""
    parser = build_parser()
    args = parser.parse_args()

    role = Role(args.role)
    storage = FileStorage(Path(args.data_dir))
    service = InventoryService(storage)

    try:
        output = _dispatch_command(service=service, role=role, args=args)
        if output is not None:
            print(output)
    except InventoryError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


def _dispatch_command(service: InventoryService, role: Role, args: argparse.Namespace) -> str | None:
    """Dispatch parsed CLI arguments to service operations."""
    if args.command == "add":
        product = Product(
            product_id=args.product_id,
            name=args.name,
            category=args.category,
            price=args.price,
            quantity=args.quantity,
            supplier=args.supplier,
        )
        created = service.add_product(role=role, product=product)
        return _json_output(created.to_dict())

    if args.command == "list":
        items = service.list_products(
            role=role,
            category=args.category,
            min_price=args.min_price,
            max_price=args.max_price,
            low_stock_threshold=args.low_stock_threshold,
        )
        return _json_output([item.to_dict() for item in items])

    if args.command == "search":
        items = service.search_products(
            role=role,
            product_id=args.product_id,
            name=args.name,
            category=args.category,
        )
        return _json_output([item.to_dict() for item in items])

    if args.command == "update":
        updates = _collect_non_null_fields(
            {
                "name": args.name,
                "category": args.category,
                "price": args.price,
                "quantity": args.quantity,
                "supplier": args.supplier,
            }
        )
        updated = service.update_product(role=role, product_id=args.product_id, updates=updates)
        return _json_output(updated.to_dict())

    if args.command == "delete":
        service.delete_product(role=role, product_id=args.product_id, confirmed=args.confirm)
        return json.dumps({"status": "deleted", "product_id": args.product_id})

    if args.command == "report":
        return _json_output(service.generate_report(role=role))

    if args.command == "export":
        exported = service.export_products_to_csv(
            role=role,
            output_path=Path(args.output),
            category=args.category,
            min_price=args.min_price,
            max_price=args.max_price,
            low_stock_threshold=args.low_stock_threshold,
        )
        return json.dumps({"status": "exported", "count": exported, "output": args.output})

    if args.command == "import":
        imported = service.import_products_from_csv(role=role, input_path=Path(args.input))
        return json.dumps({"status": "imported", "count": imported, "input": args.input})

    if args.command == "logs":
        return _json_output(service.get_transactions(role=role, limit=args.limit))

    raise ValueError(f"Unsupported command: {args.command}")


def _collect_non_null_fields(data: dict[str, Any]) -> dict[str, Any]:
    """Return only fields that have non-null values."""
    return {key: value for key, value in data.items() if value is not None}


def _json_output(payload: dict[str, Any] | list[dict[str, Any]]) -> str:
    """Render payload as pretty JSON output."""
    return json.dumps(payload, indent=2)


if __name__ == "__main__":
    main()
