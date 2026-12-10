"""Database schema inspection MCP tool."""

from __future__ import annotations

import sqlite3
from typing import Any

from db import get_connection

TABLE_DESCRIPTIONS: dict[str, str] = {
    "patients": "Stores core demographic details for each fictional patient.",
    "visits": "Stores hospital encounters (Inpatient, Emergency, Routine, Follow-up) linked to patients.",
    "diagnoses": "Stores clinical diagnoses recorded for patients, optionally linked to a specific visit.",
    "medications": "Stores prescribed medications, dosage, frequency, and duration linked to patients and visits.",
    "lab_results": "Stores laboratory test measurements, units, reference ranges, dates, and result status.",
}

RELATIONSHIP_SUMMARIES: list[dict[str, str]] = [
    {
        "relationship": "patients (1) -> visits (many)",
        "foreign_key": "visits.patient_id -> patients.patient_id",
        "description": "Each visit belongs to one patient; a patient can have zero or more hospital visits.",
    },
    {
        "relationship": "patients (1) -> diagnoses (many) and visits (1) -> diagnoses (many)",
        "foreign_key": "diagnoses.patient_id -> patients.patient_id; diagnoses.visit_id -> visits.visit_id",
        "description": "Each diagnosis is recorded for a patient and optionally associated with the visit where it was made.",
    },
    {
        "relationship": "patients (1) -> medications (many) and visits (1) -> medications (many)",
        "foreign_key": "medications.patient_id -> patients.patient_id; medications.visit_id -> visits.visit_id",
        "description": "Each medication record belongs to a patient and optionally links to the prescribing visit.",
    },
    {
        "relationship": "patients (1) -> lab_results (many) and visits (1) -> lab_results (many)",
        "foreign_key": "lab_results.patient_id -> patients.patient_id; lab_results.visit_id -> visits.visit_id",
        "description": "Each laboratory test result belongs to a patient and optionally links to the visit during which it was ordered.",
    },
]


def get_database_schema(table_name: str | None = None) -> dict[str, Any]:
    """Inspect and explain the SQLite healthcare database schema, columns, keys, and relationships.

    Args:
        table_name: Optional specific table name to inspect ('patients', 'visits',
            'diagnoses', 'medications', or 'lab_results'). If omitted, returns all tables.

    Returns:
        Structured dictionary describing tables, columns, primary keys, foreign keys,
        and entity relationships.
    """
    try:
        with get_connection(read_only=True) as conn:
            table_rows = conn.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name ASC
                """
            ).fetchall()
            available_tables = [r["name"] for r in table_rows]

            target_tables = available_tables
            if table_name is not None and table_name.strip():
                normalized = table_name.strip().lower()
                matched = next((t for t in available_tables if t.lower() == normalized), None)
                if matched is None:
                    return {
                        "status": "error",
                        "error": f"Unknown table '{table_name}'. Available tables: {available_tables}.",
                        "available_tables": available_tables,
                    }
                target_tables = [matched]

            tables_info: dict[str, Any] = {}
            for tbl in target_tables:
                col_rows = conn.execute(f'PRAGMA table_info("{tbl}")').fetchall()
                fk_rows = conn.execute(f'PRAGMA foreign_key_list("{tbl}")').fetchall()
                row_count = conn.execute(f'SELECT COUNT(*) AS cnt FROM "{tbl}"').fetchone()["cnt"]

                columns = [
                    {
                        "name": c["name"],
                        "type": c["type"],
                        "nullable": not bool(c["notnull"]),
                        "default": c["dflt_value"],
                        "primary_key": bool(c["pk"]),
                    }
                    for c in col_rows
                ]
                primary_keys = [c["name"] for c in col_rows if c["pk"]]
                foreign_keys = [
                    {
                        "column": fk["from"],
                        "references_table": fk["table"],
                        "references_column": fk["to"],
                        "on_delete": fk["on_delete"],
                    }
                    for fk in fk_rows
                ]

                tables_info[tbl] = {
                    "description": TABLE_DESCRIPTIONS.get(tbl, ""),
                    "row_count": row_count,
                    "primary_keys": primary_keys,
                    "foreign_keys": foreign_keys,
                    "columns": columns,
                }

        relationships = RELATIONSHIP_SUMMARIES
        if table_name is not None and table_name.strip():
            selected = target_tables[0]
            relationships = [
                rel for rel in RELATIONSHIP_SUMMARIES
                if selected in rel["foreign_key"]
            ]

        return {
            "status": "success",
            "database": "patients.db (SQLite, foreign_keys=ON)",
            "available_tables": available_tables,
            "tables": tables_info,
            "relationships": relationships,
        }
    except (sqlite3.Error, FileNotFoundError) as exc:
        return {"status": "error", "error": f"Database error: {exc}"}
