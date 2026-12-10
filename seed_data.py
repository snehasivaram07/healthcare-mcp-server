"""Idempotent seed script generating fictional healthcare records in patients.db."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from db import get_connection, init_db, resolve_db_path

PATIENTS: list[dict[str, Any]] = [
    {"patient_id": 1, "name": "Arthur Pendelton", "age": 74, "gender": "Male", "blood_type": "O+", "contact_number": "555-0101"},
    {"patient_id": 2, "name": "Elena Vance", "age": 58, "gender": "Female", "blood_type": "A+", "contact_number": "555-0102"},
    {"patient_id": 3, "name": "Marcus Thorne", "age": 66, "gender": "Male", "blood_type": "B+", "contact_number": "555-0103"},
    {"patient_id": 4, "name": "Priya Nair", "age": 43, "gender": "Female", "blood_type": "AB+", "contact_number": "555-0104"},
    {"patient_id": 5, "name": "Samuel Holloway", "age": 69, "gender": "Male", "blood_type": "A-", "contact_number": "555-0105"},
    {"patient_id": 6, "name": "Clara Morales", "age": 31, "gender": "Female", "blood_type": "O-", "contact_number": "555-0106"},
    {"patient_id": 7, "name": "David Kowalski", "age": 61, "gender": "Male", "blood_type": "B-", "contact_number": "555-0107"},
    {"patient_id": 8, "name": "Hannah Lindqvist", "age": 52, "gender": "Female", "blood_type": "A+", "contact_number": "555-0108"},
    {"patient_id": 9, "name": "Omar Farooq", "age": 47, "gender": "Male", "blood_type": "O+", "contact_number": "555-0109"},
    {"patient_id": 10, "name": "Beatrice Sterling", "age": 63, "gender": "Female", "blood_type": "A+", "contact_number": "555-0110"},
    {"patient_id": 11, "name": "Liam O'Connor", "age": 29, "gender": "Male", "blood_type": "O+", "contact_number": "555-0111"},
    {"patient_id": 12, "name": "Nadia Al-Mansoor", "age": 71, "gender": "Female", "blood_type": "B+", "contact_number": "555-0112"},
    {"patient_id": 13, "name": "Kenneth Brooks", "age": 55, "gender": "Male", "blood_type": "AB-", "contact_number": "555-0113"},
    {"patient_id": 14, "name": "Sophia Chen", "age": 77, "gender": "Female", "blood_type": "O+", "contact_number": "555-0114"},
    {"patient_id": 15, "name": "Gabriel Silva", "age": 38, "gender": "Male", "blood_type": "A+", "contact_number": "555-0115"},
    {"patient_id": 16, "name": "Miriam Goldstein", "age": 64, "gender": "Female", "blood_type": "O-", "contact_number": "555-0116"},
    {"patient_id": 17, "name": "Victor Alvarez", "age": 49, "gender": "Male", "blood_type": "B+", "contact_number": "555-0117"},
    {"patient_id": 18, "name": "Evelyn Park", "age": 81, "gender": "Female", "blood_type": "A-", "contact_number": "555-0118"},
    {"patient_id": 19, "name": "Thomas Becker", "age": 42, "gender": "Male", "blood_type": "O+", "contact_number": "555-0119"},
    {"patient_id": 20, "name": "Amara Okafor", "age": 35, "gender": "Female", "blood_type": "B+", "contact_number": "555-0120"},
    {"patient_id": 21, "name": "Julian Mercer", "age": 24, "gender": "Male", "blood_type": "A+", "contact_number": "555-0121"},
    {"patient_id": 22, "name": "Grace Takahashi", "age": 59, "gender": "Female", "blood_type": "O+", "contact_number": "555-0122"},
]

# Visit types: Inpatient, Emergency, Routine, Follow-up
# Only 'Inpatient' stays are eligible for inpatient readmission analysis.
VISITS: list[dict[str, Any]] = [
    # Patient 1: Inpatient readmission within 18 days (2026-09-12 -> 2026-09-30)
    {"visit_id": 1, "patient_id": 1, "visit_date": "2026-09-05", "discharge_date": "2026-09-12", "visit_type": "Inpatient", "department": "Cardiology", "attending_doctor": "Dr. Helen Carter"},
    {"visit_id": 2, "patient_id": 1, "visit_date": "2026-09-30", "discharge_date": "2026-10-06", "visit_type": "Inpatient", "department": "Cardiology", "attending_doctor": "Dr. Helen Carter"},
    {"visit_id": 3, "patient_id": 1, "visit_date": "2026-10-20", "discharge_date": "2026-10-20", "visit_type": "Follow-up", "department": "Cardiology", "attending_doctor": "Dr. Helen Carter"},
    # Patient 2: Chronic care visits (diabetes & hypertension)
    {"visit_id": 4, "patient_id": 2, "visit_date": "2026-07-14", "discharge_date": "2026-07-14", "visit_type": "Routine", "department": "Endocrinology", "attending_doctor": "Dr. Raj Patel"},
    {"visit_id": 5, "patient_id": 2, "visit_date": "2026-10-10", "discharge_date": "2026-10-10", "visit_type": "Follow-up", "department": "Internal Medicine", "attending_doctor": "Dr. Laura Kim"},
    # Patient 3: COPD / Pulmonology + Cardiology history
    {"visit_id": 6, "patient_id": 3, "visit_date": "2026-06-01", "discharge_date": "2026-06-05", "visit_type": "Inpatient", "department": "Pulmonology", "attending_doctor": "Dr. Alan Foster"},
    {"visit_id": 7, "patient_id": 3, "visit_date": "2026-08-18", "discharge_date": "2026-08-18", "visit_type": "Emergency", "department": "Emergency Medicine", "attending_doctor": "Dr. Nora Wells"},
    {"visit_id": 8, "patient_id": 3, "visit_date": "2026-11-04", "discharge_date": "2026-11-04", "visit_type": "Follow-up", "department": "Pulmonology", "attending_doctor": "Dr. Alan Foster"},
    # Patient 4: Routine & Lab monitoring
    {"visit_id": 9, "patient_id": 4, "visit_date": "2026-09-22", "discharge_date": "2026-09-22", "visit_type": "Routine", "department": "Internal Medicine", "attending_doctor": "Dr. Laura Kim"},
    {"visit_id": 10, "patient_id": 4, "visit_date": "2026-11-15", "discharge_date": "2026-11-15", "visit_type": "Follow-up", "department": "Endocrinology", "attending_doctor": "Dr. Raj Patel"},
    # Patient 5: Inpatient readmission within 14 days (2026-10-08 -> 2026-10-22) + later Follow-up
    {"visit_id": 11, "patient_id": 5, "visit_date": "2026-05-11", "discharge_date": "2026-05-11", "visit_type": "Routine", "department": "Internal Medicine", "attending_doctor": "Dr. Laura Kim"},
    {"visit_id": 12, "patient_id": 5, "visit_date": "2026-10-02", "discharge_date": "2026-10-08", "visit_type": "Inpatient", "department": "Nephrology", "attending_doctor": "Dr. Samuel Wright"},
    {"visit_id": 13, "patient_id": 5, "visit_date": "2026-10-22", "discharge_date": "2026-10-27", "visit_type": "Inpatient", "department": "Cardiology", "attending_doctor": "Dr. Helen Carter"},
    {"visit_id": 14, "patient_id": 5, "visit_date": "2026-11-18", "discharge_date": "2026-11-18", "visit_type": "Follow-up", "department": "Nephrology", "attending_doctor": "Dr. Samuel Wright"},
    # Patient 6: Routine OB/GYN / Family Medicine
    {"visit_id": 15, "patient_id": 6, "visit_date": "2026-08-09", "discharge_date": "2026-08-09", "visit_type": "Routine", "department": "Family Medicine", "attending_doctor": "Dr. Maya Lin"},
    # Patient 7: Multiple abnormal lab results
    {"visit_id": 16, "patient_id": 7, "visit_date": "2026-09-14", "discharge_date": "2026-09-18", "visit_type": "Inpatient", "department": "Gastroenterology", "attending_doctor": "Dr. Owen Grant"},
    {"visit_id": 17, "patient_id": 7, "visit_date": "2026-11-02", "discharge_date": "2026-11-02", "visit_type": "Follow-up", "department": "Gastroenterology", "attending_doctor": "Dr. Owen Grant"},
    # Patient 8: Multiple visits across departments
    {"visit_id": 18, "patient_id": 8, "visit_date": "2026-03-10", "discharge_date": "2026-03-10", "visit_type": "Routine", "department": "Family Medicine", "attending_doctor": "Dr. Maya Lin"},
    {"visit_id": 19, "patient_id": 8, "visit_date": "2026-06-21", "discharge_date": "2026-06-21", "visit_type": "Emergency", "department": "Orthopedics", "attending_doctor": "Dr. Derek Shaw"},
    {"visit_id": 20, "patient_id": 8, "visit_date": "2026-09-01", "discharge_date": "2026-09-04", "visit_type": "Inpatient", "department": "Orthopedics", "attending_doctor": "Dr. Derek Shaw"},
    {"visit_id": 21, "patient_id": 8, "visit_date": "2026-11-10", "discharge_date": "2026-11-10", "visit_type": "Follow-up", "department": "Orthopedics", "attending_doctor": "Dr. Derek Shaw"},
    # Patient 9
    {"visit_id": 22, "patient_id": 9, "visit_date": "2026-10-05", "discharge_date": "2026-10-05", "visit_type": "Emergency", "department": "Emergency Medicine", "attending_doctor": "Dr. Nora Wells"},
    # Patient 10: Inpatient discharge followed 10 days later by Emergency visit (NOT an inpatient readmission)
    {"visit_id": 23, "patient_id": 10, "visit_date": "2026-08-01", "discharge_date": "2026-08-05", "visit_type": "Inpatient", "department": "Neurology", "attending_doctor": "Dr. Priya Singh"},
    {"visit_id": 24, "patient_id": 10, "visit_date": "2026-08-15", "discharge_date": "2026-08-15", "visit_type": "Emergency", "department": "Emergency Medicine", "attending_doctor": "Dr. Nora Wells"},
    {"visit_id": 25, "patient_id": 10, "visit_date": "2026-09-10", "discharge_date": "2026-09-10", "visit_type": "Routine", "department": "Neurology", "attending_doctor": "Dr. Priya Singh"},
    # Patient 11
    {"visit_id": 26, "patient_id": 11, "visit_date": "2026-07-29", "discharge_date": "2026-07-29", "visit_type": "Emergency", "department": "Orthopedics", "attending_doctor": "Dr. Derek Shaw"},
    # Patient 12: Inpatient readmission after 45 days (outside 30-day window, inside 60-day window)
    {"visit_id": 27, "patient_id": 12, "visit_date": "2026-07-01", "discharge_date": "2026-07-06", "visit_type": "Inpatient", "department": "Pulmonology", "attending_doctor": "Dr. Alan Foster"},
    {"visit_id": 28, "patient_id": 12, "visit_date": "2026-08-20", "discharge_date": "2026-08-25", "visit_type": "Inpatient", "department": "Pulmonology", "attending_doctor": "Dr. Alan Foster"},
    # Patient 13
    {"visit_id": 29, "patient_id": 13, "visit_date": "2026-10-12", "discharge_date": "2026-10-12", "visit_type": "Routine", "department": "Cardiology", "attending_doctor": "Dr. Helen Carter"},
    # Patient 14: Inpatient readmission within 9 days (2026-10-15 -> 2026-10-24)
    {"visit_id": 30, "patient_id": 14, "visit_date": "2026-10-10", "discharge_date": "2026-10-15", "visit_type": "Inpatient", "department": "Internal Medicine", "attending_doctor": "Dr. Laura Kim"},
    {"visit_id": 31, "patient_id": 14, "visit_date": "2026-10-24", "discharge_date": "2026-10-30", "visit_type": "Inpatient", "department": "Internal Medicine", "attending_doctor": "Dr. Laura Kim"},
    # Patient 15
    {"visit_id": 32, "patient_id": 15, "visit_date": "2026-09-19", "discharge_date": "2026-09-19", "visit_type": "Routine", "department": "Family Medicine", "attending_doctor": "Dr. Maya Lin"},
    # Patient 16
    {"visit_id": 33, "patient_id": 16, "visit_date": "2026-08-27", "discharge_date": "2026-08-30", "visit_type": "Inpatient", "department": "General Surgery", "attending_doctor": "Dr. Victor Reed"},
    {"visit_id": 34, "patient_id": 16, "visit_date": "2026-09-15", "discharge_date": "2026-09-15", "visit_type": "Follow-up", "department": "General Surgery", "attending_doctor": "Dr. Victor Reed"},
    # Patient 17
    {"visit_id": 35, "patient_id": 17, "visit_date": "2026-11-01", "discharge_date": "2026-11-01", "visit_type": "Routine", "department": "Endocrinology", "attending_doctor": "Dr. Raj Patel"},
    # Patient 18: Inpatient readmission within 25 days (2026-09-10 -> 2026-10-05)
    {"visit_id": 36, "patient_id": 18, "visit_date": "2026-09-03", "discharge_date": "2026-09-10", "visit_type": "Inpatient", "department": "Cardiology", "attending_doctor": "Dr. Helen Carter"},
    {"visit_id": 37, "patient_id": 18, "visit_date": "2026-10-05", "discharge_date": "2026-10-11", "visit_type": "Inpatient", "department": "Pulmonology", "attending_doctor": "Dr. Alan Foster"},
    # Patient 19
    {"visit_id": 38, "patient_id": 19, "visit_date": "2026-10-28", "discharge_date": "2026-10-28", "visit_type": "Emergency", "department": "Emergency Medicine", "attending_doctor": "Dr. Nora Wells"},
    # Patient 20
    {"visit_id": 39, "patient_id": 20, "visit_date": "2026-11-08", "discharge_date": "2026-11-08", "visit_type": "Routine", "department": "Family Medicine", "attending_doctor": "Dr. Maya Lin"},
    # Patient 21: Minimal record (no labs or medications recorded yet)
    {"visit_id": 40, "patient_id": 21, "visit_date": "2026-11-20", "discharge_date": "2026-11-20", "visit_type": "Routine", "department": "Family Medicine", "attending_doctor": "Dr. Maya Lin"},
    # Patient 22
    {"visit_id": 41, "patient_id": 22, "visit_date": "2026-10-17", "discharge_date": "2026-10-20", "visit_type": "Inpatient", "department": "Neurology", "attending_doctor": "Dr. Priya Singh"},
]

DIAGNOSES: list[dict[str, Any]] = [
    {"patient_id": 1, "visit_id": 1, "diagnosis_name": "Congestive Heart Failure", "diagnosis_code": "I50.9", "diagnosis_date": "2026-09-05", "notes": "Fluid overload and mild dyspnea on exertion."},
    {"patient_id": 1, "visit_id": 2, "diagnosis_name": "Acute Decompensated Heart Failure", "diagnosis_code": "I50.21", "diagnosis_date": "2026-09-30", "notes": "Readmitted for diuretic adjustment."},
    {"patient_id": 1, "visit_id": 2, "diagnosis_name": "Chronic Kidney Disease, Stage 3", "diagnosis_code": "N18.3", "diagnosis_date": "2026-10-01", "notes": "Monitor renal function alongside loop diuretics."},
    {"patient_id": 2, "visit_id": 4, "diagnosis_name": "Type 2 Diabetes Mellitus", "diagnosis_code": "E11.9", "diagnosis_date": "2026-07-14", "notes": "Stable glycemic control on oral therapy."},
    {"patient_id": 2, "visit_id": 5, "diagnosis_name": "Essential Hypertension", "diagnosis_code": "I10", "diagnosis_date": "2026-10-10", "notes": "Blood pressure mildly elevated at clinic check."},
    {"patient_id": 3, "visit_id": 6, "diagnosis_name": "Chronic Obstructive Pulmonary Disease", "diagnosis_code": "J44.1", "diagnosis_date": "2026-06-01", "notes": "Exacerbation treated with bronchodilators and steroids."},
    {"patient_id": 3, "visit_id": 7, "diagnosis_name": "Acute Bronchitis", "diagnosis_code": "J20.9", "diagnosis_date": "2026-08-18", "notes": "Evaluated in ED, discharged home same day."},
    {"patient_id": 3, "visit_id": 8, "diagnosis_name": "Hyperlipidemia", "diagnosis_code": "E78.5", "diagnosis_date": "2026-11-04", "notes": "Dietary counseling and lipid monitoring."},
    {"patient_id": 4, "visit_id": 9, "diagnosis_name": "Hypothyroidism", "diagnosis_code": "E03.9", "diagnosis_date": "2026-09-22", "notes": "Routine thyroid panel follow-up."},
    {"patient_id": 4, "visit_id": 10, "diagnosis_name": "Prediabetes", "diagnosis_code": "R73.03", "diagnosis_date": "2026-11-15", "notes": "Lifestyle modification advised."},
    {"patient_id": 5, "visit_id": 11, "diagnosis_name": "Essential Hypertension", "diagnosis_code": "I10", "diagnosis_date": "2026-05-11", "notes": "Outpatient blood pressure management."},
    {"patient_id": 5, "visit_id": 12, "diagnosis_name": "Acute Kidney Injury", "diagnosis_code": "N17.9", "diagnosis_date": "2026-10-02", "notes": "Hydration and medication review during inpatient stay."},
    {"patient_id": 5, "visit_id": 13, "diagnosis_name": "Atrial Fibrillation", "diagnosis_code": "I48.91", "diagnosis_date": "2026-10-22", "notes": "Readmitted for rate control and anticoagulation."},
    {"patient_id": 6, "visit_id": 15, "diagnosis_name": "Iron Deficiency Anemia", "diagnosis_code": "D50.9", "diagnosis_date": "2026-08-09", "notes": "Oral iron supplementation started."},
    {"patient_id": 7, "visit_id": 16, "diagnosis_name": "Alcoholic Steatohepatitis", "diagnosis_code": "K70.10", "diagnosis_date": "2026-09-14", "notes": "Elevated liver transaminases noted."},
    {"patient_id": 7, "visit_id": 17, "diagnosis_name": "Chronic Kidney Disease, Stage 2", "diagnosis_code": "N18.2", "diagnosis_date": "2026-11-02", "notes": "Follow-up lab surveillance."},
    {"patient_id": 8, "visit_id": 19, "diagnosis_name": "Right Knee Meniscal Tear", "diagnosis_code": "S83.241A", "diagnosis_date": "2026-06-21", "notes": "Acute injury during recreational sports."},
    {"patient_id": 8, "visit_id": 20, "diagnosis_name": "Osteoarthritis of Right Knee", "diagnosis_code": "M17.11", "diagnosis_date": "2026-09-01", "notes": "Admitted for arthroscopic repair."},
    {"patient_id": 9, "visit_id": 22, "diagnosis_name": "Acute Gastroenteritis", "diagnosis_code": "A09", "diagnosis_date": "2026-10-05", "notes": "Rehydrated in emergency department."},
    {"patient_id": 10, "visit_id": 23, "diagnosis_name": "Transient Ischemic Attack", "diagnosis_code": "G45.9", "diagnosis_date": "2026-08-01", "notes": "Workup negative for acute infarct."},
    {"patient_id": 10, "visit_id": 24, "diagnosis_name": "Tension-Type Headache", "diagnosis_code": "G44.209", "diagnosis_date": "2026-08-15", "notes": "Evaluated in ED; non-focal neuro exam."},
    {"patient_id": 11, "visit_id": 26, "diagnosis_name": "Left Ankle Sprain", "diagnosis_code": "S93.402A", "diagnosis_date": "2026-07-29", "notes": "Supportive bracing recommended."},
    {"patient_id": 12, "visit_id": 27, "diagnosis_name": "Community-Acquired Pneumonia", "diagnosis_code": "J18.9", "diagnosis_date": "2026-07-01", "notes": "Treated with IV antibiotics."},
    {"patient_id": 12, "visit_id": 28, "diagnosis_name": "Recurrent Pleural Effusion", "diagnosis_code": "J90", "diagnosis_date": "2026-08-20", "notes": "Admitted 45 days after prior discharge."},
    {"patient_id": 13, "visit_id": 29, "diagnosis_name": "Hyperlipidemia", "diagnosis_code": "E78.5", "diagnosis_date": "2026-10-12", "notes": "Preventive cardiovascular screening."},
    {"patient_id": 14, "visit_id": 30, "diagnosis_name": "Urinary Tract Infection with Sepsis", "diagnosis_code": "N39.0", "diagnosis_date": "2026-10-10", "notes": "Responded to targeted antibiotic therapy."},
    {"patient_id": 14, "visit_id": 31, "diagnosis_name": "Dehydration and Electrolyte Imbalance", "diagnosis_code": "E86.0", "diagnosis_date": "2026-10-24", "notes": "Readmitted 9 days post-discharge."},
    {"patient_id": 15, "visit_id": 32, "diagnosis_name": "Seasonal Allergic Rhinitis", "diagnosis_code": "J30.2", "diagnosis_date": "2026-09-19", "notes": "Managed with intranasal steroid."},
    {"patient_id": 16, "visit_id": 33, "diagnosis_name": "Acute Cholecystitis", "diagnosis_code": "K81.0", "diagnosis_date": "2026-08-27", "notes": "Laparoscopic cholecystectomy performed."},
    {"patient_id": 17, "visit_id": 35, "diagnosis_name": "Type 2 Diabetes Mellitus", "diagnosis_code": "E11.9", "diagnosis_date": "2026-11-01", "notes": "Routine A1c monitoring."},
    {"patient_id": 18, "visit_id": 36, "diagnosis_name": "Coronary Artery Disease", "diagnosis_code": "I25.10", "diagnosis_date": "2026-09-03", "notes": "Chest pain evaluation and medical optimization."},
    {"patient_id": 18, "visit_id": 37, "diagnosis_name": "Community-Acquired Pneumonia", "diagnosis_code": "J18.9", "diagnosis_date": "2026-10-05", "diagnosis_notes": None} if False else {"patient_id": 18, "visit_id": 37, "diagnosis_name": "Community-Acquired Pneumonia", "diagnosis_code": "J18.9", "diagnosis_date": "2026-10-05", "notes": "Readmitted 25 days post-discharge with fever and productive cough."},
    {"patient_id": 19, "visit_id": 38, "diagnosis_name": "Nephrolithiasis", "diagnosis_code": "N20.0", "diagnosis_date": "2026-10-28", "notes": "Small ureteral stone managed conservatively."},
    {"patient_id": 20, "visit_id": 39, "diagnosis_name": "Generalized Anxiety Disorder", "diagnosis_code": "F41.1", "diagnosis_date": "2026-11-08", "notes": "Routine primary care follow-up."},
    {"patient_id": 21, "visit_id": 40, "diagnosis_name": "Annual Wellness Examination", "diagnosis_code": "Z00.00", "diagnosis_date": "2026-11-20", "notes": "No acute complaints reported."},
    {"patient_id": 22, "visit_id": 41, "diagnosis_name": "Vestibular Neuronitis", "diagnosis_code": "H81.20", "diagnosis_date": "2026-10-17", "notes": "Inpatient observation for severe vertigo."},
]

MEDICATIONS: list[dict[str, Any]] = [
    {"patient_id": 1, "visit_id": 1, "medication_name": "Furosemide", "dosage": "40 mg", "frequency": "Once daily", "start_date": "2026-09-05", "end_date": "2026-09-29"},
    {"patient_id": 1, "visit_id": 2, "medication_name": "Furosemide", "dosage": "80 mg", "frequency": "Once daily", "start_date": "2026-09-30", "end_date": None},
    {"patient_id": 1, "visit_id": 2, "medication_name": "Carvedilol", "dosage": "12.5 mg", "frequency": "Twice daily", "start_date": "2026-09-30", "end_date": None},
    {"patient_id": 2, "visit_id": 4, "medication_name": "Metformin", "dosage": "500 mg", "frequency": "Twice daily", "start_date": "2026-07-14", "end_date": None},
    {"patient_id": 2, "visit_id": 5, "medication_name": "Lisinopril", "dosage": "10 mg", "frequency": "Once daily", "start_date": "2026-10-10", "end_date": None},
    {"patient_id": 2, "visit_id": 5, "medication_name": "Atorvastatin", "dosage": "20 mg", "frequency": "Once daily at bedtime", "start_date": "2026-10-10", "end_date": None},
    {"patient_id": 3, "visit_id": 6, "medication_name": "Tiotropium", "dosage": "18 mcg", "frequency": "Once daily inhaled", "start_date": "2026-06-01", "end_date": None},
    {"patient_id": 3, "visit_id": 6, "medication_name": "Prednisone", "dosage": "40 mg", "frequency": "Once daily", "start_date": "2026-06-01", "end_date": "2026-06-07"},
    {"patient_id": 3, "visit_id": 8, "medication_name": "Rosuvastatin", "dosage": "10 mg", "frequency": "Once daily", "start_date": "2026-11-04", "end_date": None},
    {"patient_id": 4, "visit_id": 9, "medication_name": "Levothyroxine", "dosage": "50 mcg", "frequency": "Once daily before breakfast", "start_date": "2026-09-22", "end_date": None},
    {"patient_id": 5, "visit_id": 11, "medication_name": "Amlodipine", "dosage": "5 mg", "frequency": "Once daily", "start_date": "2026-05-11", "end_date": None},
    {"patient_id": 5, "visit_id": 13, "medication_name": "Metoprolol Succinate", "dosage": "50 mg", "frequency": "Once daily", "start_date": "2026-10-22", "end_date": None},
    {"patient_id": 5, "visit_id": 13, "medication_name": "Apixaban", "dosage": "5 mg", "frequency": "Twice daily", "start_date": "2026-10-22", "end_date": None},
    {"patient_id": 6, "visit_id": 15, "medication_name": "Ferrous Sulfate", "dosage": "325 mg", "frequency": "Once daily", "start_date": "2026-08-09", "end_date": "2026-11-09"},
    {"patient_id": 7, "visit_id": 16, "medication_name": "Thiamine", "dosage": "100 mg", "frequency": "Once daily", "start_date": "2026-09-14", "end_date": None},
    {"patient_id": 8, "visit_id": 20, "medication_name": "Acetaminophen", "dosage": "500 mg", "frequency": "Every 8 hours as needed", "start_date": "2026-09-01", "end_date": "2026-09-15"},
    {"patient_id": 10, "visit_id": 23, "medication_name": "Clopidogrel", "dosage": "75 mg", "frequency": "Once daily", "start_date": "2026-08-01", "end_date": None},
    {"patient_id": 12, "visit_id": 27, "medication_name": "Azithromycin", "dosage": "500 mg", "frequency": "Once daily", "start_date": "2026-07-01", "end_date": "2026-07-06"},
    {"patient_id": 13, "visit_id": 29, "medication_name": "Atorvastatin", "dosage": "10 mg", "frequency": "Once daily", "start_date": "2026-10-12", "end_date": None},
    {"patient_id": 14, "visit_id": 30, "medication_name": "Ceftriaxone", "dosage": "1 g", "frequency": "Once daily IV", "start_date": "2026-10-10", "end_date": "2026-10-15"},
    {"patient_id": 16, "visit_id": 33, "medication_name": "Ondansetron", "dosage": "4 mg", "frequency": "Every 8 hours as needed", "start_date": "2026-08-27", "end_date": "2026-09-02"},
    {"patient_id": 17, "visit_id": 35, "medication_name": "Metformin", "dosage": "1000 mg", "frequency": "Twice daily", "start_date": "2026-11-01", "end_date": None},
    {"patient_id": 18, "visit_id": 36, "medication_name": "Aspirin", "dosage": "81 mg", "frequency": "Once daily", "start_date": "2026-09-03", "end_date": None},
    {"patient_id": 18, "visit_id": 37, "medication_name": "Levofloxacin", "dosage": "750 mg", "frequency": "Once daily", "start_date": "2026-10-05", "end_date": "2026-10-12"},
    {"patient_id": 19, "visit_id": 38, "medication_name": "Tamsulosin", "dosage": "0.4 mg", "frequency": "Once daily", "start_date": "2026-10-28", "end_date": "2026-11-11"},
    {"patient_id": 20, "visit_id": 39, "medication_name": "Sertraline", "dosage": "50 mg", "frequency": "Once daily", "start_date": "2026-11-08", "end_date": None},
    {"patient_id": 22, "visit_id": 41, "medication_name": "Meclizine", "dosage": "25 mg", "frequency": "Every 8 hours as needed", "start_date": "2026-10-17", "end_date": "2026-10-25"},
]

LAB_RESULTS: list[dict[str, Any]] = [
    {"patient_id": 1, "visit_id": 2, "test_name": "BNP", "test_value": "780", "unit": "pg/mL", "reference_range": "< 100", "result_date": "2026-09-30", "status": "High"},
    {"patient_id": 1, "visit_id": 2, "test_name": "Serum Creatinine", "test_value": "1.9", "unit": "mg/dL", "reference_range": "0.7 - 1.3", "result_date": "2026-10-01", "status": "High"},
    {"patient_id": 1, "visit_id": 3, "test_name": "Potassium", "test_value": "4.3", "unit": "mEq/L", "reference_range": "3.5 - 5.1", "result_date": "2026-10-20", "status": "Normal"},
    {"patient_id": 2, "visit_id": 4, "test_name": "Hemoglobin A1c", "test_value": "7.2", "unit": "%", "reference_range": "< 5.7", "result_date": "2026-07-14", "status": "High"},
    {"patient_id": 2, "visit_id": 5, "test_name": "LDL Cholesterol", "test_value": "138", "unit": "mg/dL", "reference_range": "< 100", "result_date": "2026-10-10", "status": "High"},
    {"patient_id": 3, "visit_id": 6, "test_name": "WBC Count", "test_value": "12.4", "unit": "10^3/uL", "reference_range": "4.0 - 11.0", "result_date": "2026-06-01", "status": "High"},
    {"patient_id": 3, "visit_id": 8, "test_name": "Total Cholesterol", "test_value": "224", "unit": "mg/dL", "reference_range": "< 200", "result_date": "2026-11-04", "status": "High"},
    {"patient_id": 3, "visit_id": 8, "test_name": "Oxygen Saturation (ABG)", "test_value": "94", "unit": "%", "reference_range": "95 - 100", "result_date": "2026-11-04", "status": "Low"},
    {"patient_id": 4, "visit_id": 9, "test_name": "TSH", "test_value": "2.4", "unit": "mIU/L", "reference_range": "0.4 - 4.0", "result_date": "2026-09-22", "status": "Normal"},
    {"patient_id": 4, "visit_id": 10, "test_name": "Fasting Glucose", "test_value": "114", "unit": "mg/dL", "reference_range": "70 - 99", "result_date": "2026-11-15", "status": "High"},
    {"patient_id": 4, "visit_id": 10, "test_name": "Hemoglobin A1c", "test_value": "6.0", "unit": "%", "reference_range": "< 5.7", "result_date": "2026-11-15", "status": "High"},
    {"patient_id": 5, "visit_id": 12, "test_name": "Serum Creatinine", "test_value": "2.3", "unit": "mg/dL", "reference_range": "0.7 - 1.3", "result_date": "2026-10-02", "status": "High"},
    {"patient_id": 5, "visit_id": 13, "test_name": "Troponin I", "test_value": "0.02", "unit": "ng/mL", "reference_range": "< 0.04", "result_date": "2026-10-22", "status": "Normal"},
    {"patient_id": 5, "visit_id": 14, "test_name": "Serum Creatinine", "test_value": "1.5", "unit": "mg/dL", "reference_range": "0.7 - 1.3", "result_date": "2026-11-18", "status": "High"},
    {"patient_id": 6, "visit_id": 15, "test_name": "Hemoglobin", "test_value": "10.4", "unit": "g/dL", "reference_range": "12.0 - 15.5", "result_date": "2026-08-09", "status": "Low"},
    {"patient_id": 6, "visit_id": 15, "test_name": "Ferritin", "test_value": "11", "unit": "ng/mL", "reference_range": "15 - 150", "result_date": "2026-08-09", "status": "Low"},
    {"patient_id": 7, "visit_id": 16, "test_name": "ALT", "test_value": "118", "unit": "U/L", "reference_range": "7 - 56", "result_date": "2026-09-14", "status": "High"},
    {"patient_id": 7, "visit_id": 16, "test_name": "AST", "test_value": "142", "unit": "U/L", "reference_range": "10 - 40", "result_date": "2026-09-14", "status": "High"},
    {"patient_id": 7, "visit_id": 17, "test_name": "eGFR", "test_value": "64", "unit": "mL/min/1.73m2", "reference_range": ">= 90", "result_date": "2026-11-02", "status": "Low"},
    {"patient_id": 7, "visit_id": 17, "test_name": "Albumin", "test_value": "4.0", "unit": "g/dL", "reference_range": "3.5 - 5.0", "result_date": "2026-11-02", "status": "Normal"},
    {"patient_id": 8, "visit_id": 18, "test_name": "Vitamin D", "test_value": "34", "unit": "ng/mL", "reference_range": "30 - 100", "result_date": "2026-03-10", "status": "Normal"},
    {"patient_id": 10, "visit_id": 23, "test_name": "LDL Cholesterol", "test_value": "126", "unit": "mg/dL", "reference_range": "< 100", "result_date": "2026-08-01", "status": "High"},
    {"patient_id": 12, "visit_id": 27, "test_name": "CRP", "test_value": "48.0", "unit": "mg/L", "reference_range": "< 10.0", "result_date": "2026-07-01", "status": "High"},
    {"patient_id": 12, "visit_id": 28, "test_name": "WBC Count", "test_value": "13.2", "unit": "10^3/uL", "reference_range": "4.0 - 11.0", "result_date": "2026-08-20", "status": "High"},
    {"patient_id": 13, "visit_id": 29, "test_name": "Total Cholesterol", "test_value": "212", "unit": "mg/dL", "reference_range": "< 200", "result_date": "2026-10-12", "status": "High"},
    {"patient_id": 14, "visit_id": 30, "test_name": "Lactate", "test_value": "2.9", "unit": "mmol/L", "reference_range": "0.5 - 2.2", "result_date": "2026-10-10", "status": "High"},
    {"patient_id": 14, "visit_id": 31, "test_name": "Sodium", "test_value": "130", "unit": "mEq/L", "reference_range": "135 - 145", "result_date": "2026-10-24", "status": "Low"},
    {"patient_id": 16, "visit_id": 33, "test_name": "Total Bilirubin", "test_value": "2.1", "unit": "mg/dL", "reference_range": "0.1 - 1.2", "result_date": "2026-08-27", "status": "High"},
    {"patient_id": 17, "visit_id": 35, "test_name": "Hemoglobin A1c", "test_value": "6.8", "unit": "%", "reference_range": "< 5.7", "result_date": "2026-11-01", "status": "High"},
    {"patient_id": 18, "visit_id": 36, "test_name": "Troponin I", "test_value": "0.03", "unit": "ng/mL", "reference_range": "< 0.04", "result_date": "2026-09-03", "status": "Normal"},
    {"patient_id": 18, "visit_id": 37, "test_name": "WBC Count", "test_value": "14.8", "unit": "10^3/uL", "reference_range": "4.0 - 11.0", "result_date": "2026-10-05", "status": "High"},
    {"patient_id": 19, "visit_id": 38, "test_name": "Serum Creatinine", "test_value": "1.1", "unit": "mg/dL", "reference_range": "0.7 - 1.3", "result_date": "2026-10-28", "status": "Normal"},
    {"patient_id": 20, "visit_id": 39, "test_name": "TSH", "test_value": "1.9", "unit": "mIU/L", "reference_range": "0.4 - 4.0", "result_date": "2026-11-08", "status": "Normal"},
]


def seed_database(db_path: Path | str | None = None, *, force: bool = False) -> dict[str, Any]:
    """Populate the database with fictional healthcare data safely (idempotent).

    If records already exist and ``force`` is False, no rows are inserted.
    """
    resolved_path = resolve_db_path(db_path)
    init_db(resolved_path)

    with get_connection(resolved_path) as conn:
        existing_count = conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
        if existing_count > 0 and not force:
            return {
                "seeded": False,
                "message": f"Database already contains {existing_count} patients. Skipping seed to avoid duplicates.",
                "db_path": str(resolved_path),
                "patients_count": existing_count,
            }

        if force:
            conn.execute("DELETE FROM lab_results")
            conn.execute("DELETE FROM medications")
            conn.execute("DELETE FROM diagnoses")
            conn.execute("DELETE FROM visits")
            conn.execute("DELETE FROM patients")
            conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('patients', 'visits', 'diagnoses', 'medications', 'lab_results')")

        conn.executemany(
            """
            INSERT INTO patients (patient_id, name, age, gender, blood_type, contact_number)
            VALUES (:patient_id, :name, :age, :gender, :blood_type, :contact_number)
            """,
            PATIENTS,
        )
        conn.executemany(
            """
            INSERT INTO visits (visit_id, patient_id, visit_date, discharge_date, visit_type, department, attending_doctor)
            VALUES (:visit_id, :patient_id, :visit_date, :discharge_date, :visit_type, :department, :attending_doctor)
            """,
            VISITS,
        )
        conn.executemany(
            """
            INSERT INTO diagnoses (patient_id, visit_id, diagnosis_name, diagnosis_code, diagnosis_date, notes)
            VALUES (:patient_id, :visit_id, :diagnosis_name, :diagnosis_code, :diagnosis_date, :notes)
            """,
            DIAGNOSES,
        )
        conn.executemany(
            """
            INSERT INTO medications (patient_id, visit_id, medication_name, dosage, frequency, start_date, end_date)
            VALUES (:patient_id, :visit_id, :medication_name, :dosage, :frequency, :start_date, :end_date)
            """,
            MEDICATIONS,
        )
        conn.executemany(
            """
            INSERT INTO lab_results (patient_id, visit_id, test_name, test_value, unit, reference_range, result_date, status)
            VALUES (:patient_id, :visit_id, :test_name, :test_value, :unit, :reference_range, :result_date, :status)
            """,
            LAB_RESULTS,
        )

    return {
        "seeded": True,
        "message": "Successfully seeded fictional healthcare records.",
        "db_path": str(resolved_path),
        "patients_count": len(PATIENTS),
        "visits_count": len(VISITS),
        "diagnoses_count": len(DIAGNOSES),
        "medications_count": len(MEDICATIONS),
        "lab_results_count": len(LAB_RESULTS),
    }


if __name__ == "__main__":
    result = seed_database()
    print(result["message"])
    print(f"Database path: {result['db_path']}")
