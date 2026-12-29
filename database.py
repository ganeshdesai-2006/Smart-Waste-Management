import csv
import io
import math
import os
import random
import shutil
import sqlite3
from datetime import datetime, timedelta

BASE_DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "waste_management.db"
)

# Vercel has a read-only filesystem except for /tmp
if os.environ.get("VERCEL"):
    DB_PATH = "/tmp/waste_management.db"
    if not os.path.exists(DB_PATH) and os.path.exists(BASE_DB_PATH):
        shutil.copy2(BASE_DB_PATH, DB_PATH)
else:
    DB_PATH = BASE_DB_PATH



# Presidency University, Rajanukunte, Yelahanka, Bengaluru (campus center).
# Center is a commonly used campus reference point; individual bin coordinates
# below are PROVISIONAL (simulated) placements inside the campus area because
# exact building-level GPS coordinates could not be field-verified in this
# environment. They are stable/fixed and can be calibrated by updating the
# BIN_MARKERS / DEPOT_MARKER coordinates below and restarting the app.
# Do NOT describe them as survey-verified real coordinates.
CAMPUS_CENTER = (13.1682, 77.5354)

# Approx campus bounds (for map focus). Tight enough to show the campus.
CAMPUS_BOUNDS = [
    [13.1658, 77.5328],  # Southwest
    [13.1710, 77.5382],  # Northeast
]

# Provisional fixed coordinates for the 10 bins (inside campus).
# Format: (latitude, longitude). Stored in SQLite as (latitude, longitude).
BIN_MARKERS = [
    {"bin_name": "Bin 1",  "marker_label": "1",  "location": "Main Gate",        "latitude": 13.1662, "longitude": 77.5352, "coord_note": "Provisional (simulated) - near south/main entry area"},
    {"bin_name": "Bin 2",  "marker_label": "2",  "location": "Big Lawn",         "latitude": 13.1681, "longitude": 77.5348, "coord_note": "Provisional (simulated) - central lawn area"},
    {"bin_name": "Bin 3",  "marker_label": "3",  "location": "Small Lawn",       "latitude": 13.1676, "longitude": 77.5360, "coord_note": "Provisional (simulated) - east lawn area"},
    {"bin_name": "Bin 4",  "marker_label": "4",  "location": "Canteen",          "latitude": 13.1669, "longitude": 77.5366, "coord_note": "Provisional (simulated) - south-east canteen area"},
    {"bin_name": "Bin 5",  "marker_label": "5",  "location": "Café Coffee Day",  "latitude": 13.1687, "longitude": 77.5342, "coord_note": "Provisional (simulated) - north-west campus area"},
    {"bin_name": "Bin 6",  "marker_label": "6",  "location": "Management Block", "latitude": 13.1691, "longitude": 77.5353, "coord_note": "Provisional (simulated) - north-central block"},
    {"bin_name": "Bin 7",  "marker_label": "7",  "location": "Admission Office", "latitude": 13.1698, "longitude": 77.5340, "coord_note": "Provisional (simulated) - north/admin area"},
    {"bin_name": "Bin 8",  "marker_label": "8",  "location": "Engineering Block","latitude": 13.1696, "longitude": 77.5366, "coord_note": "Provisional (simulated) - north-east academic block"},
    {"bin_name": "Bin 9",  "marker_label": "9",  "location": "University Pitch", "latitude": 13.1683, "longitude": 77.5368, "coord_note": "Provisional (simulated) - sports/pitch area"},
    {"bin_name": "Bin 10", "marker_label": "10", "location": "Parking",          "latitude": 13.1671, "longitude": 77.5342, "coord_note": "Provisional (simulated) - south-west parking area"},
]

DEPOT_MARKER = {
    "bin_name": "Depot",
    "marker_label": "D",
    "location": "Collection Depot",
    "latitude": 13.1660,
    "longitude": 77.5338,
    "coord_note": "Provisional (simulated) - service/depot point near south-west edge",
}

# Legacy export (name kept for compatibility).
SIMULATED_BIN_COORDINATES = {m["bin_name"]: (m["latitude"], m["longitude"]) for m in BIN_MARKERS}


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def create_database():
    connection = get_connection()
    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS bins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bin_name TEXT NOT NULL,
                location TEXT NOT NULL,
                fill_level INTEGER NOT NULL,
                odor_level INTEGER NOT NULL,
                latitude REAL,
                longitude REAL
            )
        """)

        # Non-destructive migration for existing databases without lat/lng columns
        existing_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(bins)").fetchall()
        }
        if "latitude" not in existing_columns:
            connection.execute("ALTER TABLE bins ADD COLUMN latitude REAL")
        if "longitude" not in existing_columns:
            connection.execute("ALTER TABLE bins ADD COLUMN longitude REAL")

        # Default seeded readings (only used on first creation).
        default_readings = {
            "Bin 1": (85, 30),
            "Bin 2": (45, 25),
            "Bin 3": (90, 75),
            "Bin 4": (30, 20),
            "Bin 5": (60, 35),
            "Bin 6": (20, 15),
            "Bin 7": (75, 40),
            "Bin 8": (50, 30),
            "Bin 9": (95, 80),
            "Bin 10": (35, 20),
        }

        count = connection.execute(
            "SELECT COUNT(*) FROM bins"
        ).fetchone()[0]

        if count == 0:
            sample_bins = []
            for m in BIN_MARKERS:
                fill, odor = default_readings.get(m["bin_name"], (50, 30))
                sample_bins.append((
                    m["bin_name"],
                    m["location"],
                    fill,
                    odor,
                    m["latitude"],
                    m["longitude"],
                ))
            connection.executemany("""
                INSERT INTO bins
                (bin_name, location, fill_level, odor_level, latitude, longitude)
                VALUES (?, ?, ?, ?, ?, ?)
            """, sample_bins)
        else:
            # Ensure the 10 configured bins exist and have the configured fixed
            # coordinates/names. This repairs older DBs (including the prior
            # image-map version that stored x%/y% in lat/lng columns).
            existing = {
                row["bin_name"]: row
                for row in connection.execute("SELECT id, bin_name FROM bins").fetchall()
            }
            for m in BIN_MARKERS:
                if m["bin_name"] in existing:
                    connection.execute("""
                        UPDATE bins
                        SET location = ?, latitude = ?, longitude = ?
                        WHERE bin_name = ?
                    """, (m["location"], m["latitude"], m["longitude"], m["bin_name"]))
                else:
                    fill, odor = default_readings.get(m["bin_name"], (50, 30))
                    connection.execute("""
                        INSERT INTO bins
                        (bin_name, location, fill_level, odor_level, latitude, longitude)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (m["bin_name"], m["location"], fill, odor, m["latitude"], m["longitude"]))

        connection.commit()
    finally:
        connection.close()

    # Historical SQLite readings for the ML fill-level prediction model.
    # Seed once with clearly labelled SIMULATED DATA when no history exists.
    _ensure_history_table()
    _seed_simulated_history()
    _ensure_collection_history_table()


# Bin-specific simulated accumulation rates (% fill per simulated hour).
# Used only to generate SIMULATED DATA; these are not measured waste rates.
SIMULATED_FILL_RATES = {
    "Bin 1": 7.5,   # Main Gate - high footfall
    "Bin 2": 5.0,   # Big Lawn
    "Bin 3": 4.2,   # Small Lawn
    "Bin 4": 8.5,   # Canteen - high waste generation
    "Bin 5": 6.8,   # Café Coffee Day
    "Bin 6": 3.5,   # Management Block
    "Bin 7": 3.0,   # Admission Office
    "Bin 8": 5.8,   # Engineering Block
    "Bin 9": 4.5,   # University Pitch
    "Bin 10": 6.2,  # Parking
}

HISTORY_DATA_SOURCE = "SIMULATED DATA"
HISTORY_DAYS = 7
HISTORY_STEP_MINUTES = 15

# Deterministic SIMULATED residual after a user explicitly marks a bin as
# collected (within the 4-18% reset range used by simulate_next_reading).
COLLECTION_RESET_FILL = 8
COLLECTION_RESET_ODOR = 19
COLLECTION_DATA_SOURCE = "SIMULATED DATA (user-marked collection)"


def simulate_next_reading(current_fill, bin_id, hours_elapsed, rng=None):
    """Generate one coherent SIMULATED reading for a bin.

    Models gradual accumulation plus noise and occasional simulated collection
    resets so that historical and live readings follow the same process.
    Returns (fill_level, odor_level) as integers in [0, 100].
    """
    rng = rng or random
    hours_elapsed = max(0.0, float(hours_elapsed))
    rate = SIMULATED_FILL_RATES.get(bin_id, 5.0)
    drift = rate * hours_elapsed
    noise = rng.gauss(0.0, 3.0 * math.sqrt(max(hours_elapsed, 0.05)))
    fill = float(current_fill) + drift + noise

    # Simulated collection crew empties bins that are nearly full, plus a
    # small random early-collection chance.
    reset_probability = 0.002 * max(1.0, hours_elapsed * 4.0)
    if fill >= 95 or rng.random() < reset_probability:
        fill = rng.uniform(4.0, 18.0)
    fill = max(0.0, min(100.0, fill))

    odor = 14.0 + 0.62 * fill + rng.gauss(0.0, 6.0)
    odor = max(0.0, min(100.0, odor))
    return int(round(fill)), int(round(odor))


def _ensure_history_table():
    connection = get_connection()
    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS bin_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bin_id INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                fill_level INTEGER NOT NULL,
                odor_level INTEGER NOT NULL,
                data_source TEXT NOT NULL DEFAULT 'SIMULATED DATA'
            )
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_bin_history_bin_time
            ON bin_history (bin_id, timestamp)
        """)
        connection.commit()
    finally:
        connection.close()


def _seed_simulated_history():
    """Populate 7 days of 15-minute SIMULATED readings if history is empty."""
    connection = get_connection()
    try:
        row = connection.execute("SELECT COUNT(*) FROM bin_history").fetchone()
        if row[0] >= len(BIN_MARKERS) * 24:
            return

        bins = connection.execute(
            "SELECT id, bin_name, fill_level, odor_level FROM bins ORDER BY id"
        ).fetchall()
        if not bins:
            return

        rng = random.Random(20261224)
        default_readings = {
            "Bin 1": 85, "Bin 2": 45, "Bin 3": 90, "Bin 4": 30,
            "Bin 5": 60, "Bin 6": 20, "Bin 7": 75, "Bin 8": 50,
            "Bin 9": 95, "Bin 10": 35,
        }
        step = timedelta(minutes=HISTORY_STEP_MINUTES)
        now = datetime.utcnow().replace(second=0, microsecond=0)
        start = now - timedelta(days=HISTORY_DAYS)
        steps_per_day = 24 * 60 // HISTORY_STEP_MINUTES
        total_steps = HISTORY_DAYS * steps_per_day
        hours_per_step = HISTORY_STEP_MINUTES / 60.0

        rows = []
        final_readings = {}
        for bin_row in bins:
            fill = default_readings.get(bin_row["bin_name"], bin_row["fill_level"])
            odor = max(10, int(round(14 + 0.62 * fill)))
            for i in range(total_steps + 1):
                ts = (start + i * step).strftime("%Y-%m-%d %H:%M:%S")
                rows.append((bin_row["id"], ts, fill, odor, HISTORY_DATA_SOURCE))
                if i < total_steps:
                    fill, odor = simulate_next_reading(fill, bin_row["bin_name"], hours_per_step, rng)
            final_readings[bin_row["id"]] = (fill, odor)

        connection.executemany("""
            INSERT INTO bin_history (bin_id, timestamp, fill_level, odor_level, data_source)
            VALUES (?, ?, ?, ?, ?)
        """, rows)

        # Align current bin readings with the end of the simulated history.
        for bin_id, (fill, odor) in final_readings.items():
            connection.execute(
                "UPDATE bins SET fill_level = ?, odor_level = ? WHERE id = ?",
                (fill, odor, bin_id),
            )
        connection.commit()
    finally:
        connection.close()


def record_sensor_reading(bin_id, fill_level, odor_level, timestamp=None,
                          data_source=HISTORY_DATA_SOURCE):
    """Store one reading in SQLite bin_history with bin ID and timestamp."""
    ts = (timestamp or datetime.utcnow()).strftime("%Y-%m-%d %H:%M:%S")
    connection = get_connection()
    try:
        connection.execute("""
            INSERT INTO bin_history (bin_id, timestamp, fill_level, odor_level, data_source)
            VALUES (?, ?, ?, ?, ?)
        """, (bin_id, ts, fill_level, odor_level, data_source))
        connection.commit()
    finally:
        connection.close()


def get_bin_history(bin_id=None):
    """Return historical SIMULATED readings ordered by timestamp."""
    connection = get_connection()
    try:
        if bin_id is not None:
            return connection.execute("""
                SELECT bin_id, timestamp, fill_level, odor_level, data_source
                FROM bin_history
                WHERE bin_id = ?
                ORDER BY timestamp
            """, (bin_id,)).fetchall()
        return connection.execute("""
            SELECT bin_id, timestamp, fill_level, odor_level, data_source
            FROM bin_history
            ORDER BY bin_id, timestamp
        """).fetchall()
    finally:
        connection.close()


def get_history_bounds():
    """Return (first_timestamp, last_timestamp, row_count) from bin_history."""
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT MIN(timestamp), MAX(timestamp), COUNT(*) FROM bin_history"
        ).fetchone()
        return row[0], row[1], row[2]
    finally:
        connection.close()


def get_history_window(start=None, end=None, bin_id=None):
    """Return SIMULATED readings in an optional timestamp/bin window.

    ``start`` and ``end`` are inclusive 'YYYY-MM-DD HH:MM:SS' strings.
    """
    connection = get_connection()
    try:
        clauses = []
        params = []
        if start:
            clauses.append("timestamp >= ?")
            params.append(start)
        if end:
            clauses.append("timestamp <= ?")
            params.append(end)
        if bin_id:
            clauses.append("bin_id = ?")
            params.append(bin_id)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        return connection.execute("""
            SELECT id, bin_id, timestamp, fill_level, odor_level, data_source
            FROM bin_history""" + where + """
            ORDER BY timestamp, bin_id, id
        """, params).fetchall()
    finally:
        connection.close()


def get_history_count():
    connection = get_connection()
    try:
        return connection.execute("SELECT COUNT(*) FROM bin_history").fetchone()[0]
    finally:
        connection.close()


def get_all_bins():
    connection = get_connection()
    try:
        bins = connection.execute(
            "SELECT * FROM bins ORDER BY id"
        ).fetchall()
        return bins
    finally:
        connection.close()


def get_collection_bins(threshold=80):
    connection = get_connection()
    try:
        bins = connection.execute(
            "SELECT * FROM bins WHERE fill_level >= ? ORDER BY id",
            (threshold,)
        ).fetchall()
        return bins
    finally:
        connection.close()


def update_sensor_readings():
    """Generate a new SIMULATED DATA tick and log it to SQLite history.

    Each 15-second live monitoring tick represents 15 simulated minutes of
    waste accumulation, matching the historical simulation process used to
    train the fill-level prediction model. Coordinates are never changed.
    """
    _ensure_history_table()
    connection = get_connection()
    try:
        bins = connection.execute(
            "SELECT id, bin_name, fill_level, odor_level FROM bins ORDER BY id"
        ).fetchall()
        timestamp = datetime.utcnow().replace(second=0, microsecond=0)
        hours_elapsed = HISTORY_STEP_MINUTES / 60.0

        for bin in bins:
            new_fill, new_odor = simulate_next_reading(
                bin["fill_level"], bin["bin_name"], hours_elapsed
            )

            connection.execute("""
                UPDATE bins
                SET fill_level = ?, odor_level = ?
                WHERE id = ?
            """, (new_fill, new_odor, bin["id"]))

            connection.execute("""
                INSERT INTO bin_history
                (bin_id, timestamp, fill_level, odor_level, data_source)
                VALUES (?, ?, ?, ?, ?)
            """, (bin["id"], timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                  new_fill, new_odor, HISTORY_DATA_SOURCE))

        connection.commit()
    finally:
        connection.close()


def _ensure_collection_history_table():
    """Create the explicit user-marked collection history table (no backfill)."""
    connection = get_connection()
    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS collection_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bin_id INTEGER NOT NULL,
                bin_name TEXT NOT NULL,
                fill_level INTEGER NOT NULL,
                odor_level INTEGER NOT NULL,
                collected_at TEXT NOT NULL,
                route_id TEXT,
                route_details TEXT,
                estimated_route_distance REAL,
                data_source TEXT NOT NULL DEFAULT 'SIMULATED DATA (user-marked collection)'
            )
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_collection_history_time
            ON collection_history (collected_at, id)
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_collection_history_bin
            ON collection_history (bin_name, collected_at)
        """)
        connection.commit()
    finally:
        connection.close()


def _collection_filter_sql(filters):
    """Return (where_sql, params) for read-only collection history queries."""
    filters = filters or {}
    clauses = []
    params = []

    search = (filters.get("search") or "").strip()
    if search:
        clauses.append("(CAST(id AS TEXT) LIKE ? OR bin_name LIKE ? OR "
                       "IFNULL(route_id, '') LIKE ? OR IFNULL(route_details, '') LIKE ?)")
        like = "%" + search + "%"
        params.extend([like, like, like, like])

    bin_name = (filters.get("bin_name") or "").strip()
    if bin_name and bin_name.lower() != "all":
        clauses.append("bin_name = ?")
        params.append(bin_name)

    date_from = (filters.get("date_from") or "").strip()
    if date_from:
        clauses.append("collected_at >= ?")
        params.append(date_from + " 00:00:00")

    date_to = (filters.get("date_to") or "").strip()
    if date_to:
        clauses.append("collected_at <= ?")
        params.append(date_to + " 23:59:59")

    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


COLLECTION_SORT_COLUMNS = {
    "id": "id",
    "bin_id": "bin_id",
    "bin_name": "bin_name",
    "fill_level": "fill_level",
    "odor_level": "odor_level",
    "collected_at": "collected_at",
    "estimated_route_distance": "estimated_route_distance",
}


def get_collection_history(filters=None):
    """Return (records, total_matching) for the given filter/sort/page options."""
    _ensure_collection_history_table()
    filters = filters or {}
    where, params = _collection_filter_sql(filters)
    connection = get_connection()
    try:
        total = connection.execute(
            "SELECT COUNT(*) FROM collection_history" + where, params
        ).fetchone()[0]

        sort_by = COLLECTION_SORT_COLUMNS.get(
            str(filters.get("sort_by") or "collected_at").strip(), "collected_at"
        )
        sort_dir = "ASC" if str(filters.get("sort_dir") or "desc").strip().lower() == "asc" else "DESC"
        order_sql = "ORDER BY " + sort_by + " " + sort_dir + ", id DESC"

        try:
            page = max(1, int(filters.get("page", 1)))
        except (TypeError, ValueError):
            page = 1
        try:
            per_page = int(filters.get("per_page", 10))
        except (TypeError, ValueError):
            per_page = 10
        per_page = max(1, min(100, per_page))
        offset = (page - 1) * per_page

        rows = connection.execute("""
            SELECT id, bin_id, bin_name, fill_level, odor_level, collected_at,
                   route_id, route_details, estimated_route_distance, data_source
            FROM collection_history""" + where + " " + order_sql + """
            LIMIT ? OFFSET ?
        """, params + [per_page, offset]).fetchall()

        return [dict(r) for r in rows], total
    finally:
        connection.close()


def get_collection_stats(filters=None):
    """Return summary statistics for user-marked collection records."""
    _ensure_collection_history_table()
    where, params = _collection_filter_sql(filters)
    today = datetime.utcnow().strftime("%Y-%m-%d")
    connection = get_connection()
    try:
        row = connection.execute("""
            SELECT COUNT(*) AS total_collections,
                   SUM(fill_level) AS total_fill_collected,
                   AVG(fill_level) AS avg_fill_at_collection,
                   AVG(odor_level) AS avg_odor_at_collection,
                   COUNT(DISTINCT bin_name) AS distinct_bins,
                   MAX(collected_at) AS latest_collection,
                   SUM(CASE WHEN collected_at >= ? THEN 1 ELSE 0 END) AS collections_today,
                   SUM(CASE WHEN estimated_route_distance IS NOT NULL THEN 1 ELSE 0 END) AS with_route,
                   SUM(estimated_route_distance) AS total_estimated_distance
            FROM collection_history""" + where, [today + " 00:00:00"] + params).fetchone()
        return {
            "total_collections": row["total_collections"] or 0,
            "total_fill_collected": row["total_fill_collected"] or 0,
            "avg_fill_at_collection": round(row["avg_fill_at_collection"] or 0, 1),
            "avg_odor_at_collection": round(row["avg_odor_at_collection"] or 0, 1),
            "distinct_bins": row["distinct_bins"] or 0,
            "latest_collection": row["latest_collection"],
            "collections_today": row["collections_today"] or 0,
            "records_with_route": row["with_route"] or 0,
            "total_estimated_distance": round(row["total_estimated_distance"] or 0, 1),
        }
    finally:
        connection.close()


def mark_bin_collected(bin_id, route_id=None, route_details=None,
                       estimated_route_distance=None):
    """Explicitly record one completed collection and reset the bin in SQLite.

    Only called when a user marks a bin as collected; the simulation never
    creates collection_history records on its own.
    """
    _ensure_collection_history_table()
    _ensure_history_table()

    try:
        bin_id = int(bin_id)
    except (TypeError, ValueError):
        raise ValueError("Invalid bin ID.")
    if bin_id <= 0:
        raise ValueError("Invalid bin ID.")

    if estimated_route_distance is not None and estimated_route_distance != "":
        try:
            estimated_route_distance = float(estimated_route_distance)
        except (TypeError, ValueError):
            raise ValueError("Invalid estimated route distance.")
        if estimated_route_distance < 0 or estimated_route_distance > 1e9:
            raise ValueError("Estimated route distance must be a non-negative number.")
    else:
        estimated_route_distance = None

    route_id = str(route_id).strip()[:80] if route_id else None
    route_details = str(route_details).strip()[:1000] if route_details else None
    route_id = route_id or None
    route_details = route_details or None

    collected_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        bin_row = connection.execute(
            "SELECT id, bin_name, fill_level, odor_level FROM bins WHERE id = ?",
            (bin_id,),
        ).fetchone()
        if bin_row is None:
            raise ValueError("Bin not found.")

        cursor = connection.execute("""
            INSERT INTO collection_history
            (bin_id, bin_name, fill_level, odor_level, collected_at,
             route_id, route_details, estimated_route_distance, data_source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (bin_id, bin_row["bin_name"], bin_row["fill_level"],
              bin_row["odor_level"], collected_at, route_id, route_details,
              estimated_route_distance, COLLECTION_DATA_SOURCE))

        # Simulated post-collection residual (consistent with simulation resets).
        connection.execute(
            "UPDATE bins SET fill_level = ?, odor_level = ? WHERE id = ?",
            (COLLECTION_RESET_FILL, COLLECTION_RESET_ODOR, bin_id),
        )
        # Keep the labelled SIMULATED history table coherent with the bins table.
        connection.execute("""
            INSERT INTO bin_history
            (bin_id, timestamp, fill_level, odor_level, data_source)
            VALUES (?, ?, ?, ?, ?)
        """, (bin_id, collected_at, COLLECTION_RESET_FILL,
              COLLECTION_RESET_ODOR, COLLECTION_DATA_SOURCE))
        connection.commit()

        return {
            "id": cursor.lastrowid,
            "bin_id": bin_id,
            "bin_name": bin_row["bin_name"],
            "fill_level": bin_row["fill_level"],
            "odor_level": bin_row["odor_level"],
            "collected_at": collected_at,
            "route_id": route_id,
            "route_details": route_details,
            "estimated_route_distance": estimated_route_distance,
            "data_source": COLLECTION_DATA_SOURCE,
            "reset_fill_level": COLLECTION_RESET_FILL,
            "reset_odor_level": COLLECTION_RESET_ODOR,
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def export_collection_history_csv(filters=None):
    """Return collection history as a CSV string (all matching records)."""
    _ensure_collection_history_table()
    where, params = _collection_filter_sql(filters)
    filters = filters or {}
    sort_by = COLLECTION_SORT_COLUMNS.get(
        str(filters.get("sort_by") or "collected_at").strip(), "collected_at"
    )
    sort_dir = "ASC" if str(filters.get("sort_dir") or "desc").strip().lower() == "asc" else "DESC"
    connection = get_connection()
    try:
        rows = connection.execute("""
            SELECT id, bin_id, bin_name, fill_level, odor_level, collected_at,
                   route_id, route_details, estimated_route_distance, data_source
            FROM collection_history""" + where + """
            ORDER BY """ + sort_by + " " + sort_dir + """, id DESC
        """, params).fetchall()
    finally:
        connection.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Collection ID", "Bin ID", "Bin Name", "Fill Level at Collection (%)",
        "Odor Level at Collection", "Collection Date/Time (UTC)",
        "Route ID", "Route Details", "Estimated Route Distance (m)",
        "Data Source",
    ])
    for r in rows:
        writer.writerow([
            r["id"], r["bin_id"], r["bin_name"], r["fill_level"], r["odor_level"],
            r["collected_at"], r["route_id"] or "", r["route_details"] or "",
            "" if r["estimated_route_distance"] is None else r["estimated_route_distance"],
            r["data_source"],
        ])
    return output.getvalue()
