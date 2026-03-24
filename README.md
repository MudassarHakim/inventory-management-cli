# Inventory Management CLI

A production-oriented, file-based inventory management system for small retail stores, built with Python.

## Features

- Role-based access control (`admin`, `reader`)
- Product CRUD operations
- Search by product ID, name, and category
- Filtering (category, price range, low stock)
- Inventory reports (stock/value summaries)
- CSV export/import
- Transaction audit log with timestamps

## Project Structure

```text
inventory_system/
  cli.py
  exceptions.py
  models.py
  service.py
  storage.py
tests/
  test_service.py
```

## Requirements

- Python 3.11+

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .[dev]
```

## Usage

Run commands through the script entrypoint:

```bash
inventory-cli --role <admin|reader> <command> [options]
```

Or run directly:

```bash
python -m inventory_system.cli --role <admin|reader> <command> [options]
```

### Commands

- `add` — create a product
- `list` — list products with optional filters
- `search` — search by ID/name/category
- `update` — update product fields
- `delete` — delete with confirmation flag
- `report` — generate inventory summary
- `export` — export filtered products to CSV
- `import` — import products from CSV
- `logs` — view latest transaction logs

### Example

```bash
inventory-cli --role admin add \
  --product-id P100 \
  --name "USB Cable" \
  --category Electronics \
  --price 9.99 \
  --quantity 50 \
  --supplier "Wire Corp"
```

## Running Tests

```bash
python3 -m pytest -q tests
```

## Data Storage

By default, data is stored under `./data` in:

- `products.json`
- `transactions.json`

You can change this with `--data-dir`.

## Security and Reliability Notes

- Write operations are restricted to `admin` role.
- Product input is validated before persistence.
- Deletion requires explicit confirmation.
- JSON writes are atomic to reduce file corruption risk.
