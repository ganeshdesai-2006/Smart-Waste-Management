# Database Schema (SQLite)

## Database
- Engine: **SQLite** via Python's `sqlite3`
- File: `waste_management.db` in the project root
- Schema management: `database.py` (`create_database()`, `_ensure_history_table()`, `_ensure_collection_history_table()`)
- Data labelling: `bin_history.data_source` defaults to `'SIMULATED DATA'`; `collection_history.data_source` defaults to `'SIMULATED DATA (user-marked collection)'`

## Entity relationship (Mermaid)

```mermaid
erDiagram
    BINS ||--o{ BIN_HISTORY : "has simulated readings"
    BINS ||--o{ COLLECTION_HISTORY : "has collection records"

    BINS {
        INTEGER id PK
        TEXT bin_name
        TEXT location
        INTEGER fill_level
        INTEGER odor_level
        REAL latitude
        REAL longitude
    }

    BIN_HISTORY {
        INTEGER id PK
        INTEGER bin_id FK
        TEXT timestamp
        INTEGER fill_level
        INTEGER odor_level
        TEXT data_source
    }

    COLLECTION_HISTORY {
        INTEGER id PK
        INTEGER bin_id FK
        TEXT bin_name
        INTEGER fill_level
        INTEGER odor_level
        TEXT collected_at
        TEXT route_id
        TEXT route_details
        REAL estimated_route_distance
        TEXT data_source
    }
```

> `bin_id` in `bin_history` and `collection_history` is a **logical foreign key** to `bins.id`; foreign-key enforcement is not declared in the DDL.

## Tables

### 1. `bins` — current bin state
| Column | Type | Null | Notes |
|---|---|---:|---|
| `id` | INTEGER | No | PRIMARY KEY AUTOINCREMENT |
| `bin_name` | TEXT | No | Bin label (`Bin 1` ... `Bin 10`) |
| `location` | TEXT | No | Campus location label |
| `fill_level` | INTEGER | No | Current simulated fill (0–100) |
| `odor_level` | INTEGER | No | Current simulated odor value (0–100) |
| `latitude` | REAL | Yes | Fixed provisional latitude |
| `longitude` | REAL | Yes | Fixed provisional longitude |

**Implementation notes**
- `create_database()` performs a non-destructive migration adding `latitude`/`longitude` if missing.
- Exactly 10 configured bins from `BIN_MARKERS` are ensured on startup with fixed provisional coordinates.
- `update_sensor_readings()` updates only `fill_level` and `odor_level`; it does **not** modify coordinates. There is no `last_updated` column.

### 2. `bin_history` — simulated historical readings
| Column | Type | Null | Default / Notes |
|---|---|---:|---|
| `id` | INTEGER | No | PRIMARY KEY AUTOINCREMENT |
| `bin_id` | INTEGER | No | Logical FK to `bins.id` |
| `timestamp` | TEXT | No | UTC timestamp string `YYYY-MM-DD HH:MM:SS` |
| `fill_level` | INTEGER | No | Simulated fill (0–100) |
| `odor_level` | INTEGER | No | Simulated odor value (0–100) |
| `data_source` | TEXT | No | `'SIMULATED DATA'` |

**Index:** `idx_bin_history_bin_time` on `(bin_id, timestamp)`.

**Implementation notes**
- On startup, `_seed_simulated_history()` populates 7 days of 15-minute simulated readings when fewer than `len(BIN_MARKERS) * 24` (240) rows exist (`HISTORY_DAYS = 7`, `HISTORY_STEP_MINUTES = 15`), using a fixed random seed (`20261224`).
- Each 15-second live update (`update_sensor_readings()`) advances each bin by 15 simulated minutes and logs one new row.
- `mark_bin_collected()` appends a reset event row labelled as simulated collection-reset data.

### 3. `collection_history` — user-marked collection records
| Column | Type | Null | Default / Notes |
|---|---|---:|---|
| `id` | INTEGER | No | PRIMARY KEY AUTOINCREMENT (Collection ID) |
| `bin_id` | INTEGER | No | Logical FK to `bins.id` |
| `bin_name` | TEXT | No | Bin name at collection time |
| `fill_level` | INTEGER | No | Fill level at collection (pre-reset) |
| `odor_level` | INTEGER | No | Odor level at collection (pre-reset) |
| `collected_at` | TEXT | No | UTC timestamp `YYYY-MM-DD HH:MM:SS` |
| `route_id` | TEXT | Yes | Route reference when route context is attached |
| `route_details` | TEXT | Yes | Human-readable route details |
| `estimated_route_distance` | REAL | Yes | Estimated distance in meters (simulated estimate) |
| `data_source` | TEXT | No | Default `'SIMULATED DATA (user-marked collection)'` |

**Indexes**
- `idx_collection_history_time` on `(collected_at, id)`
- `idx_collection_history_bin` on `(bin_name, collected_at)`

**Implementation notes**
- No backfill or automatic records: rows exist only when a user explicitly clicks **Mark as Collected** (via `/api/collections/mark` or `/mark-collected`).
- `mark_bin_collected()` stores the pre-reset values and resets `bins.fill_level = 8`, `bins.odor_level = 19`.

## CSV export columns (actual)
`Collection ID`, `Bin ID`, `Bin Name`, `Fill Level at Collection (%)`, `Odor Level at Collection`, `Collection Date/Time (UTC)`, `Route ID`, `Route Details`, `Estimated Route Distance (m)`, `Data Source`.

## Local database state note
During documentation verification on 2026-12-27, the local `waste_management.db` contained the 3 user tables and 3 indexes listed above, with 10 `bins` rows, 7830 `bin_history` rows (2026-12-17 13:37:00 to 2026-12-27 07:53:00 UTC), and 10 `collection_history` rows from explicit mark actions. Tests use temporary SQLite files and do not modify the project database.
