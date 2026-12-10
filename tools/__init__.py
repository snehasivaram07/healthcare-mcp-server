"""Modular MCP healthcare tools package."""

from .query_tool import (
    get_patient_details,
    get_patient_diagnoses,
    get_patient_lab_results,
    get_patient_medications,
    get_patient_visits,
    search_patients,
)
from .readmission import analyze_readmissions
from .risk_summary import generate_patient_risk_summary
from .schema_tool import get_database_schema

__all__ = [
    "search_patients",
    "get_patient_details",
    "get_patient_visits",
    "get_patient_diagnoses",
    "get_patient_medications",
    "get_patient_lab_results",
    "analyze_readmissions",
    "generate_patient_risk_summary",
    "get_database_schema",
]
