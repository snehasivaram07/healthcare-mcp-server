# Healthcare MCP Server Using Python and Anthropic Claude

A modular, locally running **Healthcare Model Context Protocol (MCP) Server** built with Python, SQLite, the official MCP Python SDK (`mcp`), and the Anthropic Python SDK (`anthropic`) using **Streamable HTTP** transport.

> **Important Note:** All patient records in this project are 100% synthetic/fictional. Risk summaries are rule-based informational aids only and are **not** medical diagnoses or substitutes for professional clinical judgment.

---

## Architecture

```text
+-------------------+     Anthropic Messages API      +------------------------+
|                   | <-----------------------------> |    Anthropic Claude    |
|     client.py     |                                 |   (Tool Selection &    |
| (Claude + MCP     |     Streamable HTTP (/mcp)      |   Natural Language)    |
|  ClientSession)   | <-----------------------------> +------------------------+
+-------------------+                                            |
          |                                                      |
          v                                                      v
+------------------------------------------------------------------------------+
|                        server.py (Healthcare MCP Server)                     |
|   Registers modular tools via MCPServer + Streamable HTTP (127.0.0.1:8000)   |
+------------------------------------------------------------------------------+
          |                    |                    |                    |
          v                    v                    v                    v
+------------------+ +------------------+ +------------------+ +------------------+
| query_tool.py    | | readmission.py   | | risk_summary.py  | | schema_tool.py   |
+------------------+ +------------------+ +------------------+ +------------------+
          \                    |                    |                    /
           \                   |                    |                   /
            v                  v                    v                  v
                     +------------------------------------+
                     |  db.py -> patients.db (SQLite RO)  |
                     +------------------------------------+
```

- `client.py` **never** queries SQLite directly. Every database lookup flows through the MCP server over Streamable HTTP.
- All MCP tool queries open `patients.db` in read-only mode with `PRAGMA foreign_keys = ON` and parameterized SQL.

---

## Folder Structure

```text
healthcare_mcp/
├── .venv/
├── .claude/
│   └── settings.json
├── documentation/
│   └── README.md
├── tools/
│   ├── __init__.py
│   ├── query_tool.py
│   ├── readmission.py
│   ├── risk_summary.py
│   └── schema_tool.py
├── tests/
│   └── test_healthcare_mcp.py
├── db.py
├── patients.db
├── requirements.txt
├── seed_data.py
├── server.py
├── client.py
├── .env
├── .env.example
└── .gitignore
```

---

## Technologies Used

- **Python 3.11+**
- **SQLite (`sqlite3`)** — Local relational storage (`patients.db`) with foreign key enforcement
- **Official MCP Python SDK (`mcp`)** — `MCPServer` & `streamable_http_client` over Streamable HTTP
- **Anthropic Python SDK (`anthropic`)** — Claude Messages API with native tool calling (`tool_use` / `tool_result`)
- **`python-dotenv`** — Environment configuration via `.env`
- **`pytest`** — Automated unit and integration testing

---

## Database Schema (`patients.db`)

1. **`patients`**
   - `patient_id` (`INTEGER PRIMARY KEY AUTOINCREMENT`)
   - `name` (`TEXT NOT NULL`)
   - `age` (`INTEGER`)
   - `gender` (`TEXT`)
   - `blood_type` (`TEXT`)
   - `contact_number` (`TEXT`)
   - `created_at` (`TEXT DEFAULT CURRENT_TIMESTAMP`)
2. **`visits`**
   - `visit_id` (`INTEGER PRIMARY KEY AUTOINCREMENT`)
   - `patient_id` (`INTEGER NOT NULL`, FK -> `patients.patient_id`)
   - `visit_date` (`TEXT NOT NULL`)
   - `discharge_date` (`TEXT`)
   - `visit_type` (`TEXT NOT NULL`: `Inpatient`, `Emergency`, `Routine`, `Follow-up`)
   - `department` (`TEXT NOT NULL`)
   - `attending_doctor` (`TEXT NOT NULL`)
3. **`diagnoses`**
   - `diagnosis_id` (`INTEGER PRIMARY KEY AUTOINCREMENT`)
   - `patient_id` (`INTEGER NOT NULL`, FK -> `patients.patient_id`)
   - `visit_id` (`INTEGER`, FK -> `visits.visit_id`)
   - `diagnosis_name` (`TEXT NOT NULL`)
   - `diagnosis_code` (`TEXT`)
   - `diagnosis_date` (`TEXT NOT NULL`)
   - `notes` (`TEXT`)
4. **`medications`**
   - `medication_id` (`INTEGER PRIMARY KEY AUTOINCREMENT`)
   - `patient_id` (`INTEGER NOT NULL`, FK -> `patients.patient_id`)
   - `visit_id` (`INTEGER`, FK -> `visits.visit_id`)
   - `medication_name` (`TEXT NOT NULL`)
   - `dosage` (`TEXT`)
   - `frequency` (`TEXT`)
   - `start_date` (`TEXT NOT NULL`)
   - `end_date` (`TEXT`)
5. **`lab_results`**
   - `lab_id` (`INTEGER PRIMARY KEY AUTOINCREMENT`)
   - `patient_id` (`INTEGER NOT NULL`, FK -> `patients.patient_id`)
   - `visit_id` (`INTEGER`, FK -> `visits.visit_id`)
   - `test_name` (`TEXT NOT NULL`)
   - `test_value` (`TEXT NOT NULL`)
   - `unit` (`TEXT`)
   - `reference_range` (`TEXT`)
   - `result_date` (`TEXT NOT NULL`)
   - `status` (`TEXT NOT NULL`: `Normal`, `High`, `Low`, etc.)

---

## Available MCP Tools

| Tool Name | Module | Purpose |
| :--- | :--- | :--- |
| `search_patients` | `tools/query_tool.py` | Search patients by `patient_id` or partial `name_query`. |
| `get_patient_details` | `tools/query_tool.py` | Retrieve patient demographics (masked contact) and record counts. |
| `get_patient_visits` | `tools/query_tool.py` | Retrieve visit history, optionally `latest_only` or filtered by `visit_type`. |
| `get_patient_diagnoses` | `tools/query_tool.py` | Retrieve diagnoses joined with visit context. |
| `get_patient_medications` | `tools/query_tool.py` | Retrieve prescribed medications, optionally `active_only`. |
| `get_patient_lab_results` | `tools/query_tool.py` | Retrieve lab results, optionally `latest_only` or `abnormal_only`. |
| `analyze_readmissions` | `tools/readmission.py` | Identify inpatient readmissions within configurable `window_days` (default `30`), excluding Emergency/Routine/Follow-up visits. |
| `generate_patient_risk_summary` | `tools/risk_summary.py` | Generate a transparent rule-based informational summary with missing-data reporting and disclaimer. |
| `get_database_schema` | `tools/schema_tool.py` | Inspect tables, columns, primary keys, foreign keys, and relationships. |

---

## Installation & Environment Setup (Windows CMD / VS Code Terminal)

1. **Create and activate the virtual environment:**
   ```cmd
   python -m venv .venv
   .venv\Scripts\activate
   ```
2. **Install dependencies:**
   ```cmd
   pip install -r requirements.txt
   ```
3. **Configure `.env`:**
   Copy `.env.example` to `.env` (if not already present) and fill in your credentials:
   ```env
   ANTHROPIC_API_KEY=your_actual_anthropic_api_key
   ANTHROPIC_MODEL=claude-sonnet-4-20250514
   MCP_SERVER_URL=http://127.0.0.1:8000/mcp
   ```
4. **Initialize and seed the database (safe/idempotent):**
   ```cmd
   python db.py
   python seed_data.py
   ```

---

## Running the Application

Open **two separate terminals** with `.venv` activated:

### Terminal 1 — Start the Healthcare MCP Server
```cmd
.venv\Scripts\activate
python server.py
```
The server listens at `http://127.0.0.1:8000/mcp` using Streamable HTTP.

### Terminal 2 — Run the Claude Client
Interactive mode:
```cmd
.venv\Scripts\activate
python client.py
```
Single-question mode:
```cmd
python client.py --question "Which patients were readmitted within 30 days?"
```

---

## Example Questions to Test

1. `Show me all details of patient 5.`
2. `When did patient 5 last visit the hospital?`
3. `Show all previous hospital admissions of patient 5.`
4. `Which patients were readmitted within 30 days?`
5. `Give me a summary of patient 3's medical history.`
6. `Show the abnormal lab results for patient 7.`
7. `What medications were prescribed to patient 2?`
8. `Explain the database schema.`

---

## Running Tests

```cmd
.venv\Scripts\activate
pytest -v
```
