# AI Verification Log — Case Study 02: Smart Canteen Ordering and Billing API

## Phase 1: Environment Setup, Architecture Scaffold & Safe JSON Persistence

- **Date:** 2026-11-28
- **Status:** PASS
- **Host:** macOS `27.2.1` (`26B131`), Darwin `27.2.0` (`arm64`, Apple Silicon M5)
- **Workspace:** `/Volumes/ESD-USB/ITM ALL SUB/Python/casestudy/smart-canteen-api` (`msdos` / FAT32 external volume)
- **Python & Virtual Environment:** Python `3.14.6` (`/Volumes/ESD-USB/ITM ALL SUB/Python/casestudy/smart-canteen-api/.venv`, created with `--copies`)

### 1. Installed Core Dependencies (`requirements.txt`)
- `fastapi==0.165.0` (`starlette==1.10.0`)
- `uvicorn[standard]==0.54.0`
- `pydantic==2.14.4` (`pydantic_core==2.50.5`)
- `pytest==9.2.0`
- `httpx==0.29.0`
- `pip check`: `No broken requirements found.`

### 2. JSON Persistence Verification
- `data/menu.json`: valid JSON (`[]`)
- `data/orders.json`: valid JSON (`[]`)
- Missing files automatically created as `[]`.
- Existing valid records preserved untouched on `initialize()`.
- Malformed JSON and non-array JSON roots raise `StorageCorruptionError` without erasing or overwriting existing file contents.
- Writes use atomic temp-file + `fsync` + `os.replace`.

### 3. Static & Import Verification
- `python -m compileall -q app tests`: `0` errors.
- Direct module import check across `app.main`, `app.models.*`, `app.routes.*`, `app.services.*`, and `app.storage.*`: passed (`FastAPI title: Smart Canteen Ordering and Billing API`).

### 4. Automated Test Execution (`pytest -v`)
- **Result:** `13 passed, 1 warning in 0.33s`
- **Tests Covered:**
  - `tests/test_persistence.py` (7 tests including parametrized corruption checks on `menu.json` & `orders.json`, non-list root guard, write guard against corrupt files, and FastAPI lifespan + `/health` + `/docs` Swagger UI smoke test)
  - `tests/test_menu.py` (2 tests: `MenuItem` Decimal/extra-field validation + `MenuService` DI)
  - `tests/test_orders.py` (2 tests: `Order` item count/status validation + `OrderService` DI)
  - `tests/test_billing.py` (2 tests: `BillSummary` Decimal precision + `BillingService` DI)

### 5. Issues Detected & Resolved During Phase 1
1. **FAT32 symlink restriction on `/Volumes/ESD-USB`:** Resolved by creating `.venv` with `python3.14 -m venv --copies .venv`.
2. **macOS AppleDouble (`._*`) sidecar files on FAT32 causing `pip` `Ignoring invalid distribution` warnings:** Cleaned with `dot_clean -m` and ignored via `._*` in `.gitignore`.
3. **Direct `.venv/bin/pytest` invocation missing project root on `sys.path`:** Resolved in `tests/conftest.py` by inserting `PROJECT_ROOT` into `sys.path` so both `pytest` and `python -m pytest` run cleanly.
4. **Non-blocking upstream warning:** `StarletteDeprecationWarning` emitted by `fastapi.testclient` (`starlette 1.10.0` noting future transition from `httpx` to `httpx2`); `httpx` is retained as explicitly required by the assignment specification.

---

## Phase 2: Menu CRUD, Order Lifecycle, Historical Snapshots & Decimal Billing

- **Date:** 2026-11-28
- **Status:** PASS
- **App Version:** `0.2.0`

### 1. Static Compilation (`python -m compileall app tests`)
- Compiled all modules across `app/`, `app/models/`, `app/routes/`, `app/services/`, `app/storage/`, and `tests/` with `0` errors.

### 2. Automated Test Suite (`python -m pytest -v`)
- **Result:** `39 passed, 1 warning in 0.61s` (`0` failed, `0` skipped)
  - **Menu (`tests/test_menu.py` — 14 tests):** Pydantic v2 validation, DI check, `POST /menu` (`201`), `GET /menu` (`200`), `GET /menu/{item_id}` (`200`), `PUT /menu/{item_id}` (`200`), `DELETE /menu/{item_id}` (`204`), missing item ID (`404`), duplicate `item_id` (`409`), invalid prices (`0`, negative, `>2` decimals, non-numeric -> `422`), empty/whitespace item names (`422`).
  - **Orders (`tests/test_orders.py` — 12 tests):** Pydantic v2 validation, DI check, `POST /orders` (`201`, starts as `PLACED`, snapshots item names & prices, computes totals), `GET /orders/{order_id}` (`200`), `GET /orders` (`200`), `PATCH /orders/{order_id}/status` (`200` for valid transitions, `422` for invalid enum values, `400` when reopening terminal `COMPLETED`/`CANCELLED` orders), missing order ID (`404`), invalid quantities (`0`, negative, boolean -> `422`), unavailable menu item (`400`), missing menu item (`404`), empty order / blank student name (`422`).
  - **Billing (`tests/test_billing.py` — 5 tests):** `Decimal` + `ROUND_HALF_UP` boundary math (`15.50 * 5% = 0.775 -> 0.78`), DI check, `GET /bills/{order_id}` (`200` with subtotal, `5%` tax rate & amount, `0%` discount, grand total, and zero fake payment fields), historical snapshot preservation after menu price/name update and deletion, missing order bill (`404`).
  - **Persistence (`tests/test_persistence.py` — 8 tests):** All 7 Phase 1 initialization/corruption/Swagger UI tests plus full Phase 2 round-trip durability test (create order -> verify raw `orders.json` -> reinitialize `JsonStore`, `OrderService`, and `BillingService` -> verify order and bill persist while real `data/menu.json` and `data/orders.json` remain `[]`).

### 3. Production Data File Integrity
- `data/menu.json`: verified `[]` (untouched by tests)
- `data/orders.json`: verified `[]` (untouched by tests)
