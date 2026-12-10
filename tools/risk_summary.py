"""Rule-based informational patient risk summary MCP tool."""

from __future__ import annotations

import sqlite3
from typing import Any

from db import get_connection
from tools.query_tool import _not_found_response, _validate_patient_id
from tools.readmission import DEFAULT_READMISSION_WINDOW_DAYS, analyze_readmissions

INFORMATIONAL_DISCLAIMER = (
    "DISCLAIMER: This summary is a rule-based informational aid generated strictly from "
    "recorded database entries. It is NOT a medical or clinical diagnosis, does not predict "
    "clinical outcomes, and is NOT a substitute for evaluation by a qualified healthcare professional."
)


def generate_patient_risk_summary(patient_id: int) -> dict[str, Any]:
    """Generate a transparent, rule-based informational risk summary for a patient.

    Evaluates patient age, previous inpatient admissions, readmissions, recorded diagnoses,
    visit frequency, medications, and abnormal laboratory results. Explicitly reports any
    missing categories of information and includes a non-diagnostic disclaimer.

    Args:
        patient_id: Positive integer ID of the patient.

    Returns:
        Structured dictionary with patient info, medical history, previous admissions,
        abnormal lab results, flagged risk indicators with explanations, missing data notes,
        and an informational disclaimer.
    """
    try:
        validated_id = _validate_patient_id(patient_id)

        with get_connection(read_only=True) as conn:
            patient_row = conn.execute(
                """
                SELECT patient_id, name, age, gender, blood_type, created_at
                FROM patients
                WHERE patient_id = ?
                """,
                (validated_id,),
            ).fetchone()

            if patient_row is None:
                return _not_found_response(validated_id)

            visits = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT visit_id, visit_date, discharge_date, visit_type, department, attending_doctor
                    FROM visits
                    WHERE patient_id = ?
                    ORDER BY visit_date DESC, visit_id DESC
                    """,
                    (validated_id,),
                ).fetchall()
            ]

            diagnoses = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT diagnosis_id, visit_id, diagnosis_name, diagnosis_code, diagnosis_date, notes
                    FROM diagnoses
                    WHERE patient_id = ?
                    ORDER BY diagnosis_date DESC, diagnosis_id DESC
                    """,
                    (validated_id,),
                ).fetchall()
            ]

            medications = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT medication_id, visit_id, medication_name, dosage, frequency, start_date, end_date
                    FROM medications
                    WHERE patient_id = ?
                    ORDER BY start_date DESC, medication_id DESC
                    """,
                    (validated_id,),
                ).fetchall()
            ]

            lab_results = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT lab_id, visit_id, test_name, test_value, unit, reference_range, result_date, status
                    FROM lab_results
                    WHERE patient_id = ?
                    ORDER BY result_date DESC, lab_id DESC
                    """,
                    (validated_id,),
                ).fetchall()
            ]

        readmission_report = analyze_readmissions(
            window_days=DEFAULT_READMISSION_WINDOW_DAYS,
            patient_id=validated_id,
        )
        readmissions = readmission_report.get("readmissions", [])

        inpatient_admissions = [v for v in visits if v["visit_type"].lower() == "inpatient"]
        emergency_visits = [v for v in visits if v["visit_type"].lower() == "emergency"]
        abnormal_labs = [l for l in lab_results if l["status"].lower() != "normal"]
        active_medications = [m for m in medications if m["end_date"] is None]

        unavailable_information: list[str] = []
        if patient_row["age"] is None:
            unavailable_information.append("Patient age is not recorded.")
        if not patient_row["blood_type"]:
            unavailable_information.append("Blood type is not recorded.")
        if not visits:
            unavailable_information.append("No hospital visits are recorded.")
        elif not inpatient_admissions:
            unavailable_information.append("No prior inpatient hospital admissions are recorded.")
        if not diagnoses:
            unavailable_information.append("No diagnoses are recorded.")
        if not medications:
            unavailable_information.append("No medications are recorded.")
        if not lab_results:
            unavailable_information.append("No laboratory test results are recorded.")

        risk_indicators: list[dict[str, Any]] = []

        age = patient_row["age"]
        if isinstance(age, int) and age >= 65:
            risk_indicators.append(
                {
                    "indicator": "advanced_age",
                    "label": "Age 65 or Older",
                    "explanation": (
                        f"Patient age is {age} years (threshold >= 65), which is commonly "
                        "tracked in care-coordination reviews."
                    ),
                }
            )

        if readmissions:
            latest_readmission = readmissions[-1]
            risk_indicators.append(
                {
                    "indicator": "recent_inpatient_readmission",
                    "label": f"Inpatient Readmission Within {DEFAULT_READMISSION_WINDOW_DAYS} Days",
                    "explanation": (
                        f"Patient had {len(readmissions)} qualifying inpatient readmission(s) within "
                        f"{DEFAULT_READMISSION_WINDOW_DAYS} days; most recent occurred "
                        f"{latest_readmission['days_between_discharge_and_readmission']} day(s) after "
                        f"discharge ({latest_readmission['previous_discharge_date']} -> "
                        f"{latest_readmission['subsequent_admission_date']})."
                    ),
                }
            )

        if len(inpatient_admissions) >= 2:
            risk_indicators.append(
                {
                    "indicator": "multiple_inpatient_admissions",
                    "label": "Multiple Inpatient Admissions",
                    "explanation": (
                        f"Patient has {len(inpatient_admissions)} recorded inpatient hospital admissions "
                        "(threshold >= 2)."
                    ),
                }
            )

        if len(visits) >= 3 or len(emergency_visits) >= 2:
            risk_indicators.append(
                {
                    "indicator": "frequent_hospital_visits",
                    "label": "Frequent Healthcare Utilization",
                    "explanation": (
                        f"Patient has {len(visits)} total recorded visit(s), including "
                        f"{len(emergency_visits)} emergency visit(s) (threshold >= 3 total visits or >= 2 emergency visits)."
                    ),
                }
            )

        if abnormal_labs:
            lab_descriptions = [
                f"{l['test_name']} ({l['test_value']} {l['unit'] or ''}, status: {l['status']}, date: {l['result_date']})".strip()
                for l in abnormal_labs
            ]
            risk_indicators.append(
                {
                    "indicator": "abnormal_laboratory_results",
                    "label": "Abnormal Laboratory Results Present",
                    "explanation": (
                        f"Patient has {len(abnormal_labs)} non-normal lab result(s): "
                        + "; ".join(lab_descriptions)
                        + "."
                    ),
                }
            )

        if len(diagnoses) >= 2:
            diag_names = [d["diagnosis_name"] for d in diagnoses]
            risk_indicators.append(
                {
                    "indicator": "multiple_recorded_diagnoses",
                    "label": "Multiple Recorded Conditions",
                    "explanation": (
                        f"Patient has {len(diagnoses)} recorded diagnoses (threshold >= 2): "
                        + ", ".join(diag_names)
                        + "."
                    ),
                }
            )

        if len(active_medications) >= 3:
            med_names = [m["medication_name"] for m in active_medications]
            risk_indicators.append(
                {
                    "indicator": "multiple_active_medications",
                    "label": "Multiple Active Medications",
                    "explanation": (
                        f"Patient has {len(active_medications)} ongoing medications without an end date "
                        f"(threshold >= 3): {', '.join(med_names)}."
                    ),
                }
            )

        indicator_count = len(risk_indicators)
        if indicator_count >= 4:
            informational_tier = "Elevated (4+ rule-based indicators flagged)"
        elif indicator_count >= 2:
            informational_tier = "Moderate (2-3 rule-based indicators flagged)"
        else:
            informational_tier = "Low (0-1 rule-based indicators flagged)"

        return {
            "status": "success",
            "disclaimer": INFORMATIONAL_DISCLAIMER,
            "patient_information": {
                "patient_id": patient_row["patient_id"],
                "name": patient_row["name"],
                "age": patient_row["age"] if patient_row["age"] is not None else "Unavailable",
                "gender": patient_row["gender"] or "Unavailable",
                "blood_type": patient_row["blood_type"] or "Unavailable",
                "created_at": patient_row["created_at"],
            },
            "medical_history": {
                "diagnoses_count": len(diagnoses),
                "diagnoses": diagnoses if diagnoses else "Unavailable (no diagnoses recorded)",
                "medications_count": len(medications),
                "active_medications_count": len(active_medications),
                "medications": medications if medications else "Unavailable (no medications recorded)",
            },
            "previous_admissions_and_visits": {
                "total_visits": len(visits),
                "inpatient_admissions_count": len(inpatient_admissions),
                "emergency_visits_count": len(emergency_visits),
                "inpatient_admissions": inpatient_admissions if inpatient_admissions else "Unavailable (no inpatient admissions recorded)",
                "readmissions_within_30_days": readmissions,
            },
            "relevant_abnormal_lab_results": {
                "total_lab_results": len(lab_results),
                "abnormal_lab_count": len(abnormal_labs),
                "abnormal_labs": (
                    abnormal_labs
                    if abnormal_labs
                    else (
                        "Unavailable (no laboratory results recorded)"
                        if not lab_results
                        else "None (all recorded laboratory results are Normal)"
                    )
                ),
            },
            "rule_based_risk_assessment": {
                "informational_tier": informational_tier,
                "indicator_count": indicator_count,
                "potential_risk_indicators": risk_indicators,
            },
            "unavailable_information": unavailable_information,
        }
    except ValueError as exc:
        return {"status": "error", "error": str(exc)}
    except (sqlite3.Error, FileNotFoundError) as exc:
        return {"status": "error", "error": f"Database error: {exc}"}
