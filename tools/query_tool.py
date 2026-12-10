"""Patient query MCP tools for retrieving patient records from SQLite."""

from __future__ import annotations

import sqlite3
from typing import Any

from db import get_connection

VALID_VISIT_TYPES = {"Inpatient", "Emergency", "Routine", "Follow-up"}


def _validate_patient_id(patient_id: Any) -> int:
    """Validate that patient_id is a positive integer (rejecting booleans)."""
    if isinstance(patient_id, bool) or not isinstance(patient_id, int) or patient_id <= 0:
        raise ValueError("patient_id must be a positive integer.")
    return patient_id


def _mask_contact(contact_number: str | None) -> str | None:
    """Mask contact number to avoid exposing full patient contact details."""
    if not contact_number:
        return None
    if len(contact_number) <= 4:
        return "****"
    return f"***-{contact_number[-4:]}"


def _fetch_patient_or_error(conn: sqlite3.Connection, patient_id: int) -> dict[str, Any] | None:
    """Fetch basic patient row as a dictionary or return None if not found."""
    row = conn.execute(
        """
        SELECT patient_id, name, age, gender, blood_type, contact_number, created_at
        FROM patients
        WHERE patient_id = ?
        """,
        (patient_id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "patient_id": row["patient_id"],
        "name": row["name"],
        "age": row["age"],
        "gender": row["gender"],
        "blood_type": row["blood_type"],
        "contact_number": _mask_contact(row["contact_number"]),
        "created_at": row["created_at"],
    }


def _not_found_response(patient_id: int) -> dict[str, Any]:
    """Return a consistent structured response when a patient ID does not exist."""
    return {
        "status": "not_found",
        "error": f"No patient found with patient_id={patient_id}.",
        "patient_id": patient_id,
    }


def search_patients(
    patient_id: int | None = None,
    name_query: str | None = None,
) -> dict[str, Any]:
    """Search for patients by exact patient_id or partial case-insensitive name match.

    Args:
        patient_id: Optional positive integer ID of the patient to look up.
        name_query: Optional partial or full name to search (case-insensitive).

    Returns:
        Structured dictionary containing matching patient records or an error message.
    """
    try:
        if patient_id is None and (name_query is None or not name_query.strip()):
            return {
                "status": "error",
                "error": "Provide at least one search criterion: patient_id or a non-empty name_query.",
            }

        with get_connection(read_only=True) as conn:
            if patient_id is not None:
                validated_id = _validate_patient_id(patient_id)
                patient = _fetch_patient_or_error(conn, validated_id)
                if patient is None:
                    return _not_found_response(validated_id)
                return {
                    "status": "success",
                    "count": 1,
                    "patients": [patient],
                }

            cleaned_name = name_query.strip()  # type: ignore[union-attr]
            rows = conn.execute(
                """
                SELECT patient_id, name, age, gender, blood_type, contact_number, created_at
                FROM patients
                WHERE LOWER(name) LIKE LOWER(?)
                ORDER BY patient_id ASC
                """,
                (f"%{cleaned_name}%",),
            ).fetchall()

            patients = [
                {
                    "patient_id": r["patient_id"],
                    "name": r["name"],
                    "age": r["age"],
                    "gender": r["gender"],
                    "blood_type": r["blood_type"],
                    "contact_number": _mask_contact(r["contact_number"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
            return {
                "status": "success" if patients else "not_found",
                "count": len(patients),
                "patients": patients,
                "message": None if patients else f"No patients matched '{cleaned_name}'.",
            }
    except ValueError as exc:
        return {"status": "error", "error": str(exc)}
    except (sqlite3.Error, FileNotFoundError) as exc:
        return {"status": "error", "error": f"Database error: {exc}"}


def get_patient_details(patient_id: int) -> dict[str, Any]:
    """Retrieve basic patient demographics and high-level clinical record counts.

    Args:
        patient_id: Positive integer ID of the patient.

    Returns:
        Structured dictionary with basic patient details, last visit date, and record counts.
    """
    try:
        validated_id = _validate_patient_id(patient_id)
        with get_connection(read_only=True) as conn:
            patient = _fetch_patient_or_error(conn, validated_id)
            if patient is None:
                return _not_found_response(validated_id)

            summary_row = conn.execute(
                """
                SELECT
                    COUNT(DISTINCT v.visit_id) AS visit_count,
                    MAX(v.visit_date) AS last_visit_date,
                    COUNT(DISTINCT d.diagnosis_id) AS diagnosis_count,
                    COUNT(DISTINCT m.medication_id) AS medication_count,
                    COUNT(DISTINCT l.lab_id) AS lab_result_count
                FROM patients p
                LEFT JOIN visits v ON p.patient_id = v.patient_id
                LEFT JOIN diagnoses d ON p.patient_id = d.patient_id
                LEFT JOIN medications m ON p.patient_id = m.patient_id
                LEFT JOIN lab_results l ON p.patient_id = l.patient_id
                WHERE p.patient_id = ?
                """,
                (validated_id,),
            ).fetchone()

            return {
                "status": "success",
                "patient": patient,
                "record_summary": {
                    "visit_count": summary_row["visit_count"],
                    "last_visit_date": summary_row["last_visit_date"],
                    "diagnosis_count": summary_row["diagnosis_count"],
                    "medication_count": summary_row["medication_count"],
                    "lab_result_count": summary_row["lab_result_count"],
                },
            }
    except ValueError as exc:
        return {"status": "error", "error": str(exc)}
    except (sqlite3.Error, FileNotFoundError) as exc:
        return {"status": "error", "error": f"Database error: {exc}"}


def get_patient_visits(
    patient_id: int,
    latest_only: bool = False,
    visit_type: str | None = None,
) -> dict[str, Any]:
    """Retrieve visit history for a patient, ordered from most recent to oldest.

    Args:
        patient_id: Positive integer ID of the patient.
        latest_only: If True, return only the most recent matching visit.
        visit_type: Optional filter ('Inpatient', 'Emergency', 'Routine', 'Follow-up').

    Returns:
        Structured dictionary containing the patient's visit records.
    """
    try:
        validated_id = _validate_patient_id(patient_id)
        normalized_type: str | None = None
        if visit_type is not None and visit_type.strip():
            candidate = visit_type.strip().lower()
            matched = next((vt for vt in VALID_VISIT_TYPES if vt.lower() == candidate), None)
            if matched is None:
                return {
                    "status": "error",
                    "error": f"Invalid visit_type '{visit_type}'. Must be one of: {sorted(VALID_VISIT_TYPES)}.",
                }
            normalized_type = matched

        with get_connection(read_only=True) as conn:
            patient = _fetch_patient_or_error(conn, validated_id)
            if patient is None:
                return _not_found_response(validated_id)

            query = """
                SELECT
                    v.visit_id,
                    v.patient_id,
                    p.name AS patient_name,
                    v.visit_date,
                    v.discharge_date,
                    v.visit_type,
                    v.department,
                    v.attending_doctor
                FROM visits v
                INNER JOIN patients p ON v.patient_id = p.patient_id
                WHERE v.patient_id = ?
            """
            params: list[Any] = [validated_id]
            if normalized_type is not None:
                query += " AND v.visit_type = ?"
                params.append(normalized_type)

            query += " ORDER BY v.visit_date DESC, v.visit_id DESC"
            if latest_only:
                query += " LIMIT 1"

            rows = conn.execute(query, params).fetchall()
            visits = [dict(r) for r in rows]

            return {
                "status": "success",
                "patient_id": validated_id,
                "patient_name": patient["name"],
                "filter_visit_type": normalized_type,
                "latest_only": bool(latest_only),
                "count": len(visits),
                "visits": visits,
                "message": None if visits else "No matching visits found for this patient.",
            }
    except ValueError as exc:
        return {"status": "error", "error": str(exc)}
    except (sqlite3.Error, FileNotFoundError) as exc:
        return {"status": "error", "error": f"Database error: {exc}"}


def get_patient_diagnoses(patient_id: int) -> dict[str, Any]:
    """Retrieve all diagnoses recorded for a patient, joined with visit context.

    Args:
        patient_id: Positive integer ID of the patient.

    Returns:
        Structured dictionary containing diagnosis records ordered by date descending.
    """
    try:
        validated_id = _validate_patient_id(patient_id)
        with get_connection(read_only=True) as conn:
            patient = _fetch_patient_or_error(conn, validated_id)
            if patient is None:
                return _not_found_response(validated_id)

            rows = conn.execute(
                """
                SELECT
                    d.diagnosis_id,
                    d.patient_id,
                    p.name AS patient_name,
                    d.visit_id,
                    d.diagnosis_name,
                    d.diagnosis_code,
                    d.diagnosis_date,
                    d.notes,
                    v.visit_type,
                    v.department,
                    v.attending_doctor
                FROM diagnoses d
                INNER JOIN patients p ON d.patient_id = p.patient_id
                LEFT JOIN visits v ON d.visit_id = v.visit_id
                WHERE d.patient_id = ?
                ORDER BY d.diagnosis_date DESC, d.diagnosis_id DESC
                """,
                (validated_id,),
            ).fetchall()

            diagnoses = [dict(r) for r in rows]
            return {
                "status": "success",
                "patient_id": validated_id,
                "patient_name": patient["name"],
                "count": len(diagnoses),
                "diagnoses": diagnoses,
                "message": None if diagnoses else "No diagnoses recorded for this patient.",
            }
    except ValueError as exc:
        return {"status": "error", "error": str(exc)}
    except (sqlite3.Error, FileNotFoundError) as exc:
        return {"status": "error", "error": f"Database error: {exc}"}


def get_patient_medications(
    patient_id: int,
    active_only: bool = False,
) -> dict[str, Any]:
    """Retrieve medication history prescribed to a patient, joined with visit context.

    Args:
        patient_id: Positive integer ID of the patient.
        active_only: If True, return only ongoing medications with no end_date.

    Returns:
        Structured dictionary containing medication records ordered by start date descending.
    """
    try:
        validated_id = _validate_patient_id(patient_id)
        with get_connection(read_only=True) as conn:
            patient = _fetch_patient_or_error(conn, validated_id)
            if patient is None:
                return _not_found_response(validated_id)

            query = """
                SELECT
                    m.medication_id,
                    m.patient_id,
                    p.name AS patient_name,
                    m.visit_id,
                    m.medication_name,
                    m.dosage,
                    m.frequency,
                    m.start_date,
                    m.end_date,
                    v.department,
                    v.attending_doctor
                FROM medications m
                INNER JOIN patients p ON m.patient_id = p.patient_id
                LEFT JOIN visits v ON m.visit_id = v.visit_id
                WHERE m.patient_id = ?
            """
            if active_only:
                query += " AND m.end_date IS NULL"
            query += " ORDER BY m.start_date DESC, m.medication_id DESC"

            rows = conn.execute(query, (validated_id,)).fetchall()
            medications = [dict(r) for r in rows]
            return {
                "status": "success",
                "patient_id": validated_id,
                "patient_name": patient["name"],
                "active_only": bool(active_only),
                "count": len(medications),
                "medications": medications,
                "message": None if medications else "No matching medications found for this patient.",
            }
    except ValueError as exc:
        return {"status": "error", "error": str(exc)}
    except (sqlite3.Error, FileNotFoundError) as exc:
        return {"status": "error", "error": f"Database error: {exc}"}


def get_patient_lab_results(
    patient_id: int,
    latest_only: bool = False,
    abnormal_only: bool = False,
) -> dict[str, Any]:
    """Retrieve laboratory test results for a patient, joined with visit context.

    Args:
        patient_id: Positive integer ID of the patient.
        latest_only: If True, return only lab results from the most recent result_date.
        abnormal_only: If True, return only results where status is not 'Normal'.

    Returns:
        Structured dictionary containing laboratory test results.
    """
    try:
        validated_id = _validate_patient_id(patient_id)
        with get_connection(read_only=True) as conn:
            patient = _fetch_patient_or_error(conn, validated_id)
            if patient is None:
                return _not_found_response(validated_id)

            query = """
                SELECT
                    l.lab_id,
                    l.patient_id,
                    p.name AS patient_name,
                    l.visit_id,
                    l.test_name,
                    l.test_value,
                    l.unit,
                    l.reference_range,
                    l.result_date,
                    l.status,
                    v.department,
                    v.visit_type
                FROM lab_results l
                INNER JOIN patients p ON l.patient_id = p.patient_id
                LEFT JOIN visits v ON l.visit_id = v.visit_id
                WHERE l.patient_id = ?
            """
            params: list[Any] = [validated_id]

            if abnormal_only:
                query += " AND LOWER(l.status) != 'normal'"

            if latest_only:
                date_query = "SELECT MAX(result_date) AS max_date FROM lab_results WHERE patient_id = ?"
                date_params: list[Any] = [validated_id]
                if abnormal_only:
                    date_query += " AND LOWER(status) != 'normal'"
                max_row = conn.execute(date_query, date_params).fetchone()
                max_date = max_row["max_date"] if max_row else None
                if max_date is None:
                    return {
                        "status": "success",
                        "patient_id": validated_id,
                        "patient_name": patient["name"],
                        "latest_only": True,
                        "abnormal_only": bool(abnormal_only),
                        "count": 0,
                        "lab_results": [],
                        "message": "No matching laboratory results found for this patient.",
                    }
                query += " AND l.result_date = ?"
                params.append(max_date)

            query += " ORDER BY l.result_date DESC, l.lab_id DESC"
            rows = conn.execute(query, params).fetchall()
            labs = [dict(r) for r in rows]

            return {
                "status": "success",
                "patient_id": validated_id,
                "patient_name": patient["name"],
                "latest_only": bool(latest_only),
                "abnormal_only": bool(abnormal_only),
                "count": len(labs),
                "lab_results": labs,
                "message": None if labs else "No matching laboratory results found for this patient.",
            }
    except ValueError as exc:
        return {"status": "error", "error": str(exc)}
    except (sqlite3.Error, FileNotFoundError) as exc:
        return {"status": "error", "error": f"Database error: {exc}"}
