"""Healthcare MCP Server using the official MCP Python SDK and Streamable HTTP transport."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from db import resolve_db_path
from tools import (
    analyze_readmissions,
    generate_patient_risk_summary,
    get_database_schema,
    get_patient_details,
    get_patient_diagnoses,
    get_patient_lab_results,
    get_patient_medications,
    get_patient_visits,
    search_patients,
)

load_dotenv(Path(__file__).resolve().parent / ".env")

READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)


def create_server() -> MCPServer:
    """Create and configure the Healthcare MCP Server with all modular tools."""
    server = MCPServer(
        name="Healthcare MCP Server",
        instructions=(
            "Read-only healthcare records assistant server backed by SQLite (patients.db). "
            "Use the provided tools to look up fictional patient demographics, visits, diagnoses, "
            "medications, laboratory results, 30-day inpatient readmissions, rule-based risk "
            "summaries, and the database schema. Never fabricate patient data."
        ),
    )

    server.add_tool(
        search_patients,
        name="search_patients",
        title="Search Patients",
        description=(
            "Search for fictional patients by exact patient_id or partial case-insensitive name_query. "
            "Use this when you need to find a patient's ID by name or verify a patient exists."
        ),
        annotations=READ_ONLY_ANNOTATIONS,
    )

    server.add_tool(
        get_patient_details,
        name="get_patient_details",
        title="Get Patient Details",
        description=(
            "Retrieve basic demographic details (name, age, gender, blood type, masked contact) "
            "and record counts (visits, last visit date, diagnoses, medications, labs) for a patient_id."
        ),
        annotations=READ_ONLY_ANNOTATIONS,
    )

    server.add_tool(
        get_patient_visits,
        name="get_patient_visits",
        title="Get Patient Visits",
        description=(
            "Retrieve hospital visit history for a patient_id ordered from most recent to oldest. "
            "Set latest_only=True to find the patient's most recent visit date. "
            "Optionally filter by visit_type ('Inpatient', 'Emergency', 'Routine', or 'Follow-up')."
        ),
        annotations=READ_ONLY_ANNOTATIONS,
    )

    server.add_tool(
        get_patient_diagnoses,
        name="get_patient_diagnoses",
        title="Get Patient Diagnoses",
        description=(
            "Retrieve all recorded diagnoses (name, ICD-style code, date, clinical notes, and "
            "associated visit department/doctor) for a given patient_id."
        ),
        annotations=READ_ONLY_ANNOTATIONS,
    )

    server.add_tool(
        get_patient_medications,
        name="get_patient_medications",
        title="Get Patient Medications",
        description=(
            "Retrieve prescribed medication history (name, dosage, frequency, start/end dates, "
            "department, and prescribing doctor) for a given patient_id. "
            "Set active_only=True to view only ongoing medications."
        ),
        annotations=READ_ONLY_ANNOTATIONS,
    )

    server.add_tool(
        get_patient_lab_results,
        name="get_patient_lab_results",
        title="Get Patient Lab Results",
        description=(
            "Retrieve laboratory test results (test name, value, unit, reference range, date, status) "
            "for a patient_id. Set latest_only=True for the most recent test date, or "
            "abnormal_only=True to filter for non-Normal results."
        ),
        annotations=READ_ONLY_ANNOTATIONS,
    )

    server.add_tool(
        analyze_readmissions,
        name="analyze_readmissions",
        title="Analyze Hospital Readmissions",
        description=(
            "Identify patients readmitted as Inpatient within a configurable day window "
            "(default window_days=30) after a prior Inpatient discharge, plus patients with "
            "multiple inpatient admissions. Optionally pass patient_id to check one patient. "
            "Emergency, Routine, and Follow-up visits are excluded from inpatient readmissions."
        ),
        annotations=READ_ONLY_ANNOTATIONS,
    )

    server.add_tool(
        generate_patient_risk_summary,
        name="generate_patient_risk_summary",
        title="Generate Patient Risk Summary",
        description=(
            "Generate a transparent, rule-based informational summary for a patient_id covering "
            "demographics, medical history, previous inpatient admissions, abnormal lab results, "
            "flagged risk indicators with explanations, missing data notes, and a non-diagnostic disclaimer."
        ),
        annotations=READ_ONLY_ANNOTATIONS,
    )

    server.add_tool(
        get_database_schema,
        name="get_database_schema",
        title="Get Database Schema",
        description=(
            "Inspect the SQLite healthcare database schema, including available tables, columns, "
            "data types, primary keys, foreign keys, and table relationships. Optionally filter by table_name."
        ),
        annotations=READ_ONLY_ANNOTATIONS,
    )

    return server


mcp = create_server()


def main() -> None:
    """Start the Healthcare MCP Server using Streamable HTTP transport."""
    host = os.getenv("MCP_HOST", "127.0.0.1")
    port = int(os.getenv("MCP_PORT", "8000"))
    path = os.getenv("MCP_PATH", "/mcp")

    db_path = resolve_db_path()
    if not db_path.exists():
        print(
            f"[WARNING] Database not found at {db_path}. "
            "Run `python db.py` and `python seed_data.py` before querying tools."
        )
    else:
        print(f"Using healthcare database: {db_path}")

    print(f"Starting Healthcare MCP Server (Streamable HTTP) at http://{host}:{port}{path}")
    try:
        mcp.run(
            transport="streamable-http",
            host=host,
            port=port,
            streamable_http_path=path,
        )
    except KeyboardInterrupt:
        print("\nHealthcare MCP Server stopped.")


if __name__ == "__main__":
    main()
