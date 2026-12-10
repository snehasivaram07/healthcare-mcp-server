"""Automated tests for Healthcare MCP Server, SQLite layer, tools, and Streamable HTTP discovery."""

from __future__ import annotations

import asyncio
import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from client import convert_mcp_tools_to_anthropic, run_conversation_turn
from db import get_connection, init_db
from seed_data import PATIENTS, seed_database
from tools.query_tool import (
    get_patient_details,
    get_patient_diagnoses,
    get_patient_lab_results,
    get_patient_medications,
    get_patient_visits,
    search_patients,
)
from tools.readmission import analyze_readmissions
from tools.risk_summary import INFORMATIONAL_DISCLAIMER, generate_patient_risk_summary
from tools.schema_tool import get_database_schema


@pytest.fixture()
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Create and seed an isolated temporary SQLite database for each test."""
    db_file = tmp_path / "test_patients.db"
    monkeypatch.setenv("HEALTHCARE_DB_PATH", str(db_file))
    seed_database(db_file)
    return db_file


def _find_free_port() -> int:
    """Find an available localhost TCP port for MCP server integration tests."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_database_initialization_and_foreign_keys(tmp_path: Path) -> None:
    db_file = tmp_path / "init_check.db"
    init_db(db_file)

    with get_connection(db_file) as conn:
        fk_status = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        assert fk_status == 1

        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        assert tables == {"patients", "visits", "diagnoses", "medications", "lab_results"}

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO visits (patient_id, visit_date, discharge_date, visit_type, department, attending_doctor)
                VALUES (99999, '2026-10-01', '2026-10-02', 'Inpatient', 'Cardiology', 'Dr. Test')
                """
            )


def test_idempotent_seeding(tmp_path: Path) -> None:
    db_file = tmp_path / "seed_check.db"
    first = seed_database(db_file)
    second = seed_database(db_file)

    assert first["seeded"] is True
    assert first["patients_count"] == len(PATIENTS)
    assert len(PATIENTS) >= 20
    assert second["seeded"] is False
    assert second["patients_count"] == len(PATIENTS)


def test_patient_query_tools(temp_db: Path) -> None:
    details = get_patient_details(5)
    assert details["status"] == "success"
    assert details["patient"]["name"] == "Samuel Holloway"
    assert details["patient"]["contact_number"] == "***-0105"
    assert details["record_summary"]["visit_count"] == 4

    search_by_name = search_patients(name_query="holloway")
    assert search_by_name["status"] == "success"
    assert search_by_name["count"] == 1
    assert search_by_name["patients"][0]["patient_id"] == 5

    latest_visit = get_patient_visits(3, latest_only=True)
    assert latest_visit["status"] == "success"
    assert latest_visit["count"] == 1
    assert latest_visit["visits"][0]["visit_date"] == "2026-11-04"

    inpatient_visits = get_patient_visits(5, visit_type="Inpatient")
    assert inpatient_visits["status"] == "success"
    assert inpatient_visits["count"] == 2
    assert all(v["visit_type"] == "Inpatient" for v in inpatient_visits["visits"])

    diagnoses = get_patient_diagnoses(5)
    assert diagnoses["status"] == "success"
    assert diagnoses["count"] == 3

    meds = get_patient_medications(2)
    assert meds["status"] == "success"
    assert meds["count"] == 3
    med_names = {m["medication_name"] for m in meds["medications"]}
    assert {"Metformin", "Lisinopril", "Atorvastatin"} == med_names

    latest_labs = get_patient_lab_results(4, latest_only=True)
    assert latest_labs["status"] == "success"
    assert latest_labs["count"] == 2
    assert all(l["result_date"] == "2026-11-15" for l in latest_labs["lab_results"])

    abnormal_labs = get_patient_lab_results(7, abnormal_only=True)
    assert abnormal_labs["status"] == "success"
    assert abnormal_labs["count"] == 3
    assert all(l["status"] != "Normal" for l in abnormal_labs["lab_results"])


def test_missing_patient_and_invalid_inputs(temp_db: Path) -> None:
    missing = get_patient_details(9999)
    assert missing["status"] == "not_found"

    missing_visits = get_patient_visits(9999)
    assert missing_visits["status"] == "not_found"

    missing_risk = generate_patient_risk_summary(9999)
    assert missing_risk["status"] == "not_found"

    invalid_id = get_patient_details(-3)
    assert invalid_id["status"] == "error"

    invalid_bool = get_patient_details(True)  # type: ignore[arg-type]
    assert invalid_bool["status"] == "error"

    invalid_visit_type = get_patient_visits(5, visit_type="Surgical")
    assert invalid_visit_type["status"] == "error"

    invalid_window = analyze_readmissions(window_days=-5)
    assert invalid_window["status"] == "error"


def test_readmission_calculations_and_exclusions(temp_db: Path) -> None:
    report_30 = analyze_readmissions(window_days=30)
    assert report_30["status"] == "success"
    readmitted_ids = {r["patient_id"] for r in report_30["readmissions"]}
    # Patients 1 (18d), 5 (14d), 14 (9d), 18 (25d)
    assert readmitted_ids == {1, 5, 14, 18}

    # Patient 10 had Inpatient -> Emergency after 10 days: must NOT count as inpatient readmission
    p10_report = analyze_readmissions(window_days=30, patient_id=10)
    assert p10_report["status"] == "success"
    assert p10_report["was_readmitted_within_window"] is False
    assert p10_report["inpatient_admission_count"] == 1

    # Patient 5 had Inpatient -> Inpatient after 14 days
    p5_report = analyze_readmissions(window_days=30, patient_id=5)
    assert p5_report["was_readmitted_within_window"] is True
    assert p5_report["readmissions"][0]["days_between_discharge_and_readmission"] == 14

    # Patient 12 had Inpatient -> Inpatient after 45 days: excluded at 30, included at 60
    report_60 = analyze_readmissions(window_days=60)
    readmitted_60_ids = {r["patient_id"] for r in report_60["readmissions"]}
    assert 12 in readmitted_60_ids


def test_risk_summary_indicators_and_missing_data(temp_db: Path) -> None:
    p1_summary = generate_patient_risk_summary(1)
    assert p1_summary["status"] == "success"
    assert p1_summary["disclaimer"] == INFORMATIONAL_DISCLAIMER
    assert "contact_number" not in p1_summary["patient_information"]
    indicator_keys = {
        ind["indicator"]
        for ind in p1_summary["rule_based_risk_assessment"]["potential_risk_indicators"]
    }
    assert "advanced_age" in indicator_keys
    assert "recent_inpatient_readmission" in indicator_keys
    assert "abnormal_laboratory_results" in indicator_keys

    # Patient 21 has no medications and no lab results recorded
    p21_summary = generate_patient_risk_summary(21)
    assert p21_summary["status"] == "success"
    assert any("medications" in msg.lower() for msg in p21_summary["unavailable_information"])
    assert any("laboratory" in msg.lower() for msg in p21_summary["unavailable_information"])


def test_database_schema_tool(temp_db: Path) -> None:
    full_schema = get_database_schema()
    assert full_schema["status"] == "success"
    assert set(full_schema["available_tables"]) == {
        "diagnoses",
        "lab_results",
        "medications",
        "patients",
        "visits",
    }

    lab_schema = get_database_schema(table_name="lab_results")
    assert lab_schema["status"] == "success"
    assert list(lab_schema["tables"].keys()) == ["lab_results"]
    fk_cols = {fk["column"] for fk in lab_schema["tables"]["lab_results"]["foreign_keys"]}
    assert fk_cols == {"patient_id", "visit_id"}

    bad_table = get_database_schema(table_name="nonexistent")
    assert bad_table["status"] == "error"


def test_mcp_server_streamable_http_discovery_and_execution(temp_db: Path) -> None:
    """Start the real MCP server over Streamable HTTP, discover tools, and execute tool calls."""
    port = _find_free_port()
    env = os.environ.copy()
    env["MCP_HOST"] = "127.0.0.1"
    env["MCP_PORT"] = str(port)
    env["MCP_PATH"] = "/mcp"
    env["HEALTHCARE_DB_PATH"] = str(temp_db)

    proc = subprocess.Popen(
        [sys.executable, str(ROOT_DIR / "server.py")],
        cwd=str(ROOT_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    server_url = f"http://127.0.0.1:{port}/mcp"

    try:
        # Wait for the TCP port to accept connections
        deadline = time.time() + 15.0
        while time.time() < deadline:
            if proc.poll() is not None:
                output = proc.stdout.read() if proc.stdout else ""
                pytest.fail(f"MCP server exited prematurely:\n{output}")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                    break
            except OSError:
                time.sleep(0.2)
        else:
            pytest.fail("Timed out waiting for Healthcare MCP Server to bind port.")

        async def _verify_mcp_session() -> None:
            async with streamable_http_client(server_url) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    tools_result = await session.list_tools()
                    discovered_names = {t.name for t in tools_result.tools}
                    expected_names = {
                        "search_patients",
                        "get_patient_details",
                        "get_patient_visits",
                        "get_patient_diagnoses",
                        "get_patient_medications",
                        "get_patient_lab_results",
                        "analyze_readmissions",
                        "generate_patient_risk_summary",
                        "get_database_schema",
                    }
                    assert discovered_names == expected_names

                    anthropic_tools = convert_mcp_tools_to_anthropic(tools_result.tools)
                    assert len(anthropic_tools) == 9
                    for tool_def in anthropic_tools:
                        assert "name" in tool_def
                        assert "description" in tool_def and tool_def["description"]
                        assert "input_schema" in tool_def

                    # Execute a tool directly over MCP
                    call_res = await session.call_tool("get_patient_details", {"patient_id": 5})
                    assert not call_res.is_error
                    payload = json.loads(call_res.content[0].text)
                    assert payload["patient"]["name"] == "Samuel Holloway"

                    # Exercise client.py's Claude tool-calling loop using a mock Anthropic client
                    class FakeMessages:
                        def __init__(self) -> None:
                            self.calls = 0

                        def create(self, **kwargs):
                            self.calls += 1
                            if self.calls == 1:
                                return SimpleNamespace(
                                    content=[
                                        SimpleNamespace(
                                            type="tool_use",
                                            id="toolu_test_01",
                                            name="analyze_readmissions",
                                            input={"window_days": 30},
                                        )
                                    ]
                                )
                            # Verify tool_result was passed back to Claude
                            last_msg = kwargs["messages"][-1]
                            assert last_msg["role"] == "user"
                            assert last_msg["content"][0]["type"] == "tool_result"
                            assert "Samuel Holloway" in last_msg["content"][0]["content"]
                            return SimpleNamespace(
                                content=[
                                    SimpleNamespace(
                                        type="text",
                                        text="Patients 1, 5, 14, and 18 were readmitted within 30 days.",
                                    )
                                ]
                            )

                    fake_anthropic = SimpleNamespace(messages=FakeMessages())
                    messages: list[dict] = []
                    answer = await run_conversation_turn(
                        fake_anthropic,  # type: ignore[arg-type]
                        "claude-test-model",
                        session,
                        anthropic_tools,
                        messages,
                        "Which patients were readmitted within 30 days?",
                        verbose=False,
                    )
                    assert "Patients 1, 5, 14, and 18" in answer

        asyncio.run(_verify_mcp_session())
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
