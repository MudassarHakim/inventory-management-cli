# Inventory Management System — Detailed Code Explanation

## 1) Overview

This project is a command-line inventory management system with:

- Role-based access (`admin`, `reader`)
- Product CRUD operations
- Search and filtering
- Low-stock visibility
- CSV import/export
- Transaction/audit logging
- File-based persistence (JSON)

The system is intentionally modular to keep responsibilities separate and maintainable.

---

## 2) Project Structure

```text
inventory_system/
  __init__.py
  cli.py
  exceptions.py
  models.py
  service.py
  storage.py
tests/
  test_service.py
pyproject.toml
```

### What each file does

- `cli.py`: Command parsing, user input handling, command dispatch
- `service.py`: Core business logic and authorization checks
- `storage.py`: JSON file persistence and atomic writes
- `models.py`: Domain objects (`Product`, `TransactionEntry`, `Role`)
- `exceptions.py`: Typed domain exceptions
- `test_service.py`: Unit tests for service behaviors
- `pyproject.toml`: Packaging, script entrypoint, pytest config

---

## 3) Execution Flow

1. User runs CLI command.
2. `cli.main()` parses arguments and builds dependencies:
   - `FileStorage(Path(data_dir))`
   - `InventoryService(storage)`
3. `_dispatch_command(...)` routes to specific service method.
4. `InventoryService` validates role + business rules.
5. Service reads/writes via `FileStorage`.
6. Service writes a transaction log entry for tracked operations.
7. CLI prints JSON output or error to `stderr` with exit code `1`.

---

## 4) Domain Models (`models.py`)

## `Role`

Enum-like role values:

- `Role.ADMIN` → full read/write access
- `Role.READER` → read-only operations

## `Product`

Data model fields:

- `product_id: str`
- `name: str`
- `category: str`
- `price: float`
- `quantity: int`
- `supplier: str`

Helpers:

- `to_dict()` for JSON serialization
- `from_dict()` for object reconstruction from stored data

## `TransactionEntry`

Audit log model:

- `operation` (`create`, `update`, `delete`, `import`, `export`)
- `product_id` (or `*` for bulk ops)
- `details`
- `timestamp` (UTC ISO-8601)

---

## 5) Exceptions (`exceptions.py`)

Custom exceptions keep business errors explicit:

- `InventoryError`: base class
- `ValidationError`: invalid input/business constraint violations
- `NotFoundError`: missing product/entity
- `PermissionDeniedError`: unauthorized role action

CLI catches `InventoryError` and prints a user-friendly message.

---

## 6) Storage Layer (`storage.py`)

`FileStorage` persists data in a configurable directory:

- `products.json`
- `transactions.json`

### Key methods

- `load_products()` → returns `list[Product]`
- `save_products(products)` → writes current product state
- `append_transaction(entry)` → appends log entry
- `load_transactions()` → returns raw transaction list

### Atomic writes

`_atomic_write_json(...)` writes to `*.tmp` first, then renames. This reduces risk of partial/corrupted files if execution is interrupted.

---

## 7) Business Logic (`service.py`)

`InventoryService` is the core of the application. It enforces:

- Role authorization
- Input/business validation
- Product lifecycle management
- Reporting/export/import behaviors
- Audit logging

## 7.1 Authorization

- `_require_admin(role)` for write operations
- `_require_reader_or_admin(role)` for reads

Write methods (`add`, `update`, `delete`, `import`) are admin-only.

## 7.2 Validation

`_validate_product(product)` enforces:

- required non-empty strings (`product_id`, `name`, `category`, `supplier`)
- `price >= 0`
- `quantity >= 0`

## 7.3 CRUD + Search/Filter

- `add_product(...)`
  - checks duplicate ID
  - validates product
  - saves and logs

- `list_products(...)`
  - optional filters: `category`, `min_price`, `max_price`, `low_stock_threshold`

- `search_products(...)`
  - query by exact ID, partial name, exact category

- `update_product(...)`
  - merges non-null updates
  - validates updated entity
  - replaces and logs

- `delete_product(...)`
  - requires explicit `confirmed=True`
  - logs deletion

## 7.4 Reports

`generate_report(...)` returns:

- `total_products`
- `total_units`
- `total_inventory_value`
- `category_stock` (category → summed quantity)

## 7.5 CSV Export/Import

- `export_products_to_csv(...)`
  - applies same filters as list
  - writes CSV with fixed schema
  - logs export

- `import_products_from_csv(...)`
  - validates each row as `Product`
  - skips duplicate IDs
  - saves merged list
  - logs import

## 7.6 Transaction Access

- `get_transactions(role, limit=20)`
  - read access for admin/reader
  - validates positive limit
  - returns latest N entries

---

## 8) CLI Layer (`cli.py`)

The CLI is built with `argparse` and exposed as:

```bash
inventory-cli
```

Global args:

- `--role admin|reader` (required)
- `--data-dir ./data` (optional)

### Commands

1. `add`
   - required: `--product-id --name --category --price --quantity --supplier`

2. `list`
   - optional filters: `--category --min-price --max-price --low-stock-threshold`

3. `search`
   - optional: `--product-id --name --category`

4. `update`
   - required: `--product-id`
   - optional updates: `--name --category --price --quantity --supplier`

5. `delete`
   - required: `--product-id`
   - safety: `--confirm`

6. `report`

7. `export`
   - required: `--output`
   - supports same filters as `list`

8. `import`
   - required: `--input`

9. `logs`
   - optional: `--limit` (default `20`)

---

## 9) Test Coverage (`tests/test_service.py`)

Tests cover major service paths:

- product creation/listing
- read/write role enforcement
- update/search behavior
- delete confirmation enforcement
- successful deletion
- report calculations
- CSV export/import behavior
- low-stock filtering
- update of non-existent product

`pytest` fixture uses `tmp_path` to isolate storage and avoid cross-test contamination.

---

## 10) Error Handling Strategy

- Business and validation errors throw typed exceptions from `exceptions.py`.
- CLI catches all `InventoryError` exceptions, prints clear message, exits with non-zero code.
- This separation keeps domain logic independent from presentation and easier to test.

---

## 11) Security and Robustness Notes

- **Role guardrails:** Admin-only mutations reduce accidental/unauthorized writes.
- **Delete confirmation:** Prevents accidental destructive operations.
- **Input validation:** Blocks invalid numeric and empty-string values.
- **Atomic writes:** Limits file corruption risk during persistence.
- **No global mutable state:** Runtime behavior stays predictable and testable.

Potential production hardening for future iterations:

- file locking for concurrent writers
- encrypted audit logs and immutable log strategy
- stronger identity/authn instead of role flag input
- structured logging with correlation IDs

---

## 12) Typical Usage Examples

```bash
# Add product as admin
inventory-cli --role admin add \
  --product-id P100 --name "USB Cable" --category Electronics \
  --price 9.99 --quantity 50 --supplier "Wire Corp"

# List all products
inventory-cli --role reader list

# List low stock products
inventory-cli --role reader list --low-stock-threshold 10

# Update quantity
inventory-cli --role admin update --product-id P100 --quantity 45

# Generate report
inventory-cli --role reader report

# Export filtered products
inventory-cli --role reader export --output ./exports/electronics.csv --category Electronics

# Import products from CSV
inventory-cli --role admin import --input ./exports/electronics.csv

# View latest transaction logs
inventory-cli --role reader logs --limit 10
```

---

## 13) Design Rationale Summary

- **Separation of concerns:** CLI, service, storage, models, and exceptions are isolated by responsibility.
- **DRY principles:** Shared validation/filtering/reporting logic centralized in service methods.
- **Type safety and readability:** Type hints + explicit control flow improve maintainability.
- **Testability:** Business logic is independent and directly unit-tested.
- **Operational safety:** Confirmation checks, controlled exceptions, and atomic persistence provide a safer baseline for real usage.
