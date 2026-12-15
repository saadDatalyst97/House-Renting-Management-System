"""SQLite data-access layer for the House Renting Management System.

Every function here only talks to the database. Business rules
(validation, state transitions) live in house_renting.py.
"""
import os
import sqlite3
from contextlib import contextmanager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "houses.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

# Inserted only when the database file is created for the first time.
SAMPLE_HOUSES = [
    (1, "New York", "Manhattan", 3, 2500, "Available"),
    (2, "Los Angeles", "Hollywood", 2, 1800, "Available"),
    (3, "Chicago", "Downtown", 4, 3200, "Rented"),
    (4, "Houston", "Midtown", 1, 1200, "Available"),
]


@contextmanager
def connect(db_path=DEFAULT_DB_PATH):
    """Open a connection; commit on success, roll back on any error."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path=DEFAULT_DB_PATH):
    """Create the tables from schema.sql.

    Returns True if the database was created just now (no houses table before).
    """
    with connect(db_path) as conn:
        existing = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'houses'"
        ).fetchone()
        with open(SCHEMA_PATH, encoding="utf-8") as schema_file:
            conn.executescript(schema_file.read())
        return existing is None


# ---------- houses ----------

def insert_house(conn, house_id, city, location, rooms, rent, status="Available"):
    conn.execute(
        "INSERT INTO houses (id, city, location, rooms, rent, status) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (house_id, city, location, rooms, rent, status),
    )


def get_house(conn, house_id):
    return conn.execute("SELECT * FROM houses WHERE id = ?", (house_id,)).fetchone()


def get_all_houses(conn):
    return conn.execute("SELECT * FROM houses ORDER BY id").fetchall()


def get_houses_by_status(conn, status):
    return conn.execute(
        "SELECT * FROM houses WHERE status = ? ORDER BY id", (status,)
    ).fetchall()


def count_by_status(conn):
    row = conn.execute(
        "SELECT COUNT(*) AS total, "
        "COALESCE(SUM(status = 'Available'), 0) AS available, "
        "COALESCE(SUM(status = 'Rented'), 0) AS rented "
        "FROM houses"
    ).fetchone()
    return {"total": row["total"], "available": row["available"], "rented": row["rented"]}


def city_location_exists(conn, city, location, exclude_id=None):
    query = "SELECT 1 FROM houses WHERE LOWER(city) = LOWER(?) AND LOWER(location) = LOWER(?)"
    params = [city, location]
    if exclude_id is not None:
        query += " AND id != ?"
        params.append(exclude_id)
    return conn.execute(query, params).fetchone() is not None


def update_house(conn, house_id, city, location, rooms, rent):
    conn.execute(
        "UPDATE houses SET city = ?, location = ?, rooms = ?, rent = ? WHERE id = ?",
        (city, location, rooms, rent, house_id),
    )


def delete_house(conn, house_id):
    conn.execute("DELETE FROM houses WHERE id = ?", (house_id,))


def set_status(conn, house_id, new_status, required_status):
    """Change status only if the house is currently in required_status.

    One atomic UPDATE, so two requests can never rent the same house twice.
    Returns True if a row was changed.
    """
    cursor = conn.execute(
        "UPDATE houses SET status = ? WHERE id = ? AND status = ?",
        (new_status, house_id, required_status),
    )
    return cursor.rowcount == 1


# ---------- searching ----------

def search_text(conn, text):
    """Partial, case-insensitive match on city or location."""
    text = text.lower()
    return conn.execute(
        "SELECT * FROM houses "
        "WHERE instr(LOWER(city), ?) > 0 OR instr(LOWER(location), ?) > 0 "
        "ORDER BY id",
        (text, text),
    ).fetchall()


def filter_text(conn, text):
    """Partial, case-insensitive match on id, city or location."""
    text = text.lower()
    return conn.execute(
        "SELECT * FROM houses "
        "WHERE instr(CAST(id AS TEXT), ?) > 0 "
        "OR instr(LOWER(city), ?) > 0 OR instr(LOWER(location), ?) > 0 "
        "ORDER BY id",
        (text, text, text),
    ).fetchall()


def search_field(conn, field, text):
    """Partial, case-insensitive match on one column (city or location)."""
    if field not in ("city", "location"):
        raise ValueError("field must be 'city' or 'location'")
    return conn.execute(
        f"SELECT * FROM houses WHERE instr(LOWER({field}), ?) > 0 ORDER BY id",
        (text.lower(),),
    ).fetchall()


# ---------- activities ----------

def log_activity(conn, message):
    conn.execute("INSERT INTO activities (message) VALUES (?)", (message,))


def get_recent_activities(conn, limit=10):
    rows = conn.execute(
        "SELECT message FROM activities ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [row["message"] for row in rows]