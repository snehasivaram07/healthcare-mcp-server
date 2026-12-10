"""Database configuration, connection management, and schema initialization for patients.db."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "patients.db"


def resolve_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve the SQLite database path independent of the working directory."""
    if db_path is not None:
        return Path(db_path).resolve()
    env_db_path = os.getenv("HEALTHCARE_DB_PATH")
    if env_db_path:
        return Path(env_db_path).resolve()
    return DEFAULT_DB_PATH


@contextmanager
def get_connection(
    db_path: Path | str | None = None,
    *,
    read_only: bool = False,
) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection and guarantee cleanup on exit.

    Enables ``PRAGMA foreign_keys = ON`` and sets ``sqlite3.Row`` as the
    row factory so columns can be accessed by name.
    """
    resolved_path = resolve_db_path(db_path)

    if read_only:
        if not resolved_path.exists():
            raise FileNotFoundError(
                f"Database file not found at {resolved_path}. "
                "Run db.py and seed_data.py first."
            )
        uri = f"{resolved_path.as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
    else:
        resolved_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(resolved_path))

    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
        if not read_only:
            conn.commit()
    except Exception:
        if not read_only:
            conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS patients (
    patient_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    age INTEGER,
    gender TEXT,
    blood_type TEXT,
    contact_number TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS visits (
    visit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    visit_date TEXT NOT NULL,
    discharge_date TEXT,
    visit_type TEXT NOT NULL,
    department TEXT NOT NULL,
    attending_doctor TEXT NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS diagnoses (
    diagnosis_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    visit_id INTEGER,
    diagnosis_name TEXT NOT NULL,
    diagnosis_code TEXT,
    diagnosis_date TEXT NOT NULL,
    notes TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (visit_id) REFERENCES visits(visit_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS medications (
    medication_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    visit_id INTEGER,
    medication_name TEXT NOT NULL,
    dosage TEXT,
    frequency TEXT,
    start_date TEXT NOT NULL,
    end_date TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (visit_id) REFERENCES visits(visit_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS lab_results (
    lab_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    visit_id INTEGER,
    test_name TEXT NOT NULL,
    test_value TEXT NOT NULL,
    unit TEXT,
    reference_range TEXT,
    result_date TEXT NOT NULL,
    status TEXT NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (visit_id) REFERENCES visits(visit_id) ON DELETE SET NULL
);
"""


def init_db(db_path: Path | str | None = None) -> Path:
    """Create the SQLite database file and initialize all five tables."""
    resolved_path = resolve_db_path(db_path)
    with get_connection(resolved_path) as conn:
        conn.executescript(SCHEMA_SQL)
    return resolved_path


if __name__ == "__main__":
    created_path = init_db()
    print(f"Initialized healthcare database at: {created_path}")
