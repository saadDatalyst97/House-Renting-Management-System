-- schema.sql
-- Database design for the House Renting Management System (SQLite)

CREATE TABLE IF NOT EXISTS houses (
    id       INTEGER PRIMARY KEY,
    city     TEXT    NOT NULL CHECK (length(trim(city)) > 0),
    location TEXT    NOT NULL CHECK (length(trim(location)) > 0),
    rooms    INTEGER NOT NULL CHECK (rooms > 0),
    rent     INTEGER NOT NULL CHECK (rent > 0),
    status   TEXT    NOT NULL DEFAULT 'Available'
             CHECK (status IN ('Available', 'Rented'))
);

-- One house per city + location (case-insensitive)
CREATE UNIQUE INDEX IF NOT EXISTS idx_houses_city_location
    ON houses (LOWER(city), LOWER(location));

-- Recent activity shown on the dashboard
CREATE TABLE IF NOT EXISTS activities (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    message    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);