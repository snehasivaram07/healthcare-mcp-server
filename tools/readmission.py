"""Hospital readmission analysis MCP tool."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any

from db import get_connection
from tools.query_tool import _fetch_patient_or_error, _not_found_response, _validate_patient_id

DEFAULT_READMISSION_WINDOW_DAYS = 30


def _parse_iso_date(date_str: str | None) -> datetime | None:
    """Parse an ISO YYYY-MM-DD date string safely."""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str.strip()[:10], "%Y-%m-%d")
    except ValueError:
        return None


def analyze_readmissions(
    window_days: int = DEFAULT_READMISSION_WINDOW_DAYS,
    patient_id: int | None = None,
) -> dict[str, Any]:
    """Identify patients with inpatient hospital readmissions within a configurable day window.

    Only visits with ``visit_type = 'Inpatient'`` are evaluated. Emergency, Routine,
    and Follow-up outpatient visits are explicitly excluded from inpatient readmission
    calculations.

    Args:
        window_days: Maximum days between prior inpatient discharge and subsequent
            inpatient admission to classify as a readmission (default: 30).
        patient_id: Optional positive integer ID to check a specific patient.

    Returns:
        Structured dictionary detailing the readmission rule, qualifying readmission
        events, and patients with multiple inpatient admissions.
    """
    try:
        if isinstance(window_days, bool) or not isinstance(window_days, int) or window_days < 0:
            return {
                "status": "error",
                "error": "window_days must be a non-negative integer.",
            }

        validated_patient_id: int | None = None
        if patient_id is not None:
            validated_patient_id = _validate_patient_id(patient_id)

        with get_connection(read_only=True) as conn:
            patient_record: dict[str, Any] | None = None
            if validated_patient_id is not None:
                patient_record = _fetch_patient_or_error(conn, validated_patient_id)
                if patient_record is None:
                    return _not_found_response(validated_patient_id)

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
                WHERE LOWER(v.visit_type) = 'inpatient'
            """
            params: list[Any] = []
            if validated_patient_id is not None:
                query += " AND v.patient_id = ?"
                params.append(validated_patient_id)

            query += " ORDER BY v.patient_id ASC, v.visit_date ASC, v.visit_id ASC"
            rows = conn.execute(query, params).fetchall()

        visits_by_patient: dict[int, list[dict[str, Any]]] = {}
        for row in rows:
            pid = row["patient_id"]
            visits_by_patient.setdefault(pid, []).append(dict(row))

        readmissions: list[dict[str, Any]] = []
        multiple_admissions: list[dict[str, Any]] = []

        for pid, stays in visits_by_patient.items():
            if len(stays) >= 2:
                multiple_admissions.append(
                    {
                        "patient_id": pid,
                        "patient_name": stays[0]["patient_name"],
                        "inpatient_admission_count": len(stays),
                        "admissions": [
                            {
                                "visit_id": s["visit_id"],
                                "admission_date": s["visit_date"],
                                "discharge_date": s["discharge_date"],
                                "department": s["department"],
                                "attending_doctor": s["attending_doctor"],
                            }
                            for s in stays
                        ],
                    }
                )

            for idx in range(1, len(stays)):
                prev_stay = stays[idx - 1]
                curr_stay = stays[idx]

                prev_discharge = _parse_iso_date(prev_stay["discharge_date"])
                curr_admission = _parse_iso_date(curr_stay["visit_date"])
                if prev_discharge is None or curr_admission is None:
                    continue

                days_between = (curr_admission - prev_discharge).days
                if 0 <= days_between <= window_days:
                    readmissions.append(
                        {
                            "patient_id": pid,
                            "patient_name": curr_stay["patient_name"],
                            "previous_visit_id": prev_stay["visit_id"],
                            "previous_admission_date": prev_stay["visit_date"],
                            "previous_discharge_date": prev_stay["discharge_date"],
                            "previous_department": prev_stay["department"],
                            "subsequent_visit_id": curr_stay["visit_id"],
                            "subsequent_admission_date": curr_stay["visit_date"],
                            "subsequent_department": curr_stay["department"],
                            "days_between_discharge_and_readmission": days_between,
                        }
                    )

        response: dict[str, Any] = {
            "status": "success",
            "readmission_rule": (
                f"Subsequent Inpatient admission occurring 0 to {window_days} days after a prior "
                "Inpatient discharge date. Emergency, Routine, and Follow-up visits are excluded."
            ),
            "window_days": window_days,
            "readmission_count": len(readmissions),
            "readmissions": readmissions,
            "patients_with_multiple_inpatient_admissions_count": len(multiple_admissions),
            "patients_with_multiple_inpatient_admissions": multiple_admissions,
        }

        if validated_patient_id is not None and patient_record is not None:
            response["patient_id"] = validated_patient_id
            response["patient_name"] = patient_record["name"]
            response["was_readmitted_within_window"] = len(readmissions) > 0
            response["inpatient_admission_count"] = len(visits_by_patient.get(validated_patient_id, []))

        return response
    except ValueError as exc:
        return {"status": "error", "error": str(exc)}
    except (sqlite3.Error, FileNotFoundError) as exc:
        return {"status": "error", "error": f"Database error: {exc}"}
