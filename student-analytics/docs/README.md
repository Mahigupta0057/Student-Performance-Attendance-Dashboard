# Student Academic Performance Analytics System

An end-to-end, industry-grade academic and attendance analytics platform built with **Python (pandas, numpy, matplotlib, seaborn, fpdf2, openpyxl, oracledb, pytest)**, **Oracle SQL / PL-SQL**, and **Power BI**.

---

## 1. System Overview & Architecture

```
+-----------------------+      +-----------------------------+      +---------------------------+
|  Phase 1: Data Gen    | ---> | Phase 3: Python ETL & DQ    | ---> | Phase 2: Oracle SQL/PLSQL |
|  generate_data.py     |      | data_quality.py             |      | 01_schema..08_tests.sql   |
|  - 550 + 25 students  |      | clean_transform.py          |      | - Constraints & Triggers  |
|  - 5 depts, 6 sems    |      | analytics.py & alerts.py    |      | - Functions & Procedures  |
|  - Dirty injections   |      | reports.py (CSV/XLSX/PDF)   |      | - Analytic Views & Ranks  |
+-----------------------+      +--------------+--------------+      +-------------+-------------+
                                              |                                   |
                                              v                                   v
                               +--------------------------------------------------+
                               |          Phase 5: Power BI 4-Page Dashboard      |
                               | Star Schema CSVs / Oracle Views + DAX + Theme    |
                               +--------------------------------------------------+
```

---

## 2. Tech Stack
- **Data Engineering & Analytics:** Python 3.13, `pandas`, `numpy`, `python-dotenv`
- **Database & Procedural Logic:** Oracle SQL / PL-SQL (`python-oracledb` driver)
- **Reporting & Visualization:** `matplotlib`, `seaborn`, `openpyxl` (Excel), `fpdf2` (PDF)
- **Automated Testing:** `pytest` + Oracle PL/SQL test suite (`sql/08_tests.sql`)
- **Business Intelligence:** Power BI Desktop (Star Schema, DAX, Custom Theme JSON, Bookmarks, Drill-Through)

---

## 3. Project Structure
```
student-analytics/
├── data/
│   ├── raw/                  # Seeded synthetic raw CSVs + dirty-data injections
│   ├── cleaned/              # Cleaned relational CSVs + Power BI star-schema CSVs
│   └── manual_verification.csv
├── sql/                      # 01_schema.sql .. 08_tests.sql
├── python/                   # Modular ETL, DQ, analytics, alerts, Oracle loader, reports
├── tests/                    # Pytest suite + custom pass/fail summary hook
├── powerbi/                  # Star schema, DAX measures, theme.json, specs, setup guide
├── reports/                  # CSV, Excel, PDF reports & Matplotlib/Seaborn PNG charts
├── docs/                     # README, ER & Star diagrams, KPI docs, data dictionary, demo script
├── requirements.txt
├── .env.example
└── CHECKLIST.md
```

---

## 4. Setup & Configuration

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your Oracle credentials and any institutional threshold overrides:
   ```bash
   cp .env.example .env
   ```
3. **Configurable Thresholds (Institutional Priority):**
   > **Important:** Institutional rules take priority over default thresholds. All thresholds (`ATTENDANCE_MIN_PCT=75.0`, `ATTENDANCE_CRITICAL_PCT=60.0`, `PASS_MARK_PCT=40.0`, `EXCELLENT_PCT=90.0`, `DECLINE_ALERT_DROP_PCT=10.0`, `LOW_SUBJECT_AVG_PCT=55.0`) and `GRADE_SCALE` boundaries are stored externally in `.env` / `python/config.py` and in Oracle `CONFIG_THRESHOLDS` / `GRADE_SCALE` tables — never hardcoded inside queries or business logic.

---

## 5. How to Run Each Phase

### Phase 1 — Generate Synthetic Data (Seeded & Reproducible)
```bash
python python/generate_data.py
```
Generates `data/raw/subjects_raw.csv` (210 subjects), `data/raw/students_raw.csv` (587 rows including 12 duplicates), `data/raw/academic_records_raw.csv` (23,150 rows with deliberate anomalies), and `data/manual_verification.csv` (25 manually verifiable edge-case students).

### Phase 2 — Oracle SQL / PL-SQL Setup & Verification
Execute the SQL scripts in numerical order in SQL*Plus, SQLcl, or SQL Developer (or pass `--init-schema` to `load_to_oracle.py`):
1. `sql/01_schema.sql` — Tables + `DEPARTMENTS`, `CONFIG_THRESHOLDS`, `GRADE_SCALE` seed data
2. `sql/02_constraints.sql` — PK, FK, UNIQUE, CHECK (`marks <= max`, `0 <= attended <= conducted`)
3. `sql/03_functions.sql` — `FN_GET_THRESHOLD`, `FN_ATTENDANCE_PCT` (zero-class safe), `FN_GET_GRADE`, `FN_GET_GRADE_POINTS`, `FN_PERF_CATEGORY`
4. `sql/04_procedures.sql` — `SP_UPSERT_MARK_AND_ATTENDANCE`, `SP_CALCULATE_RESULTS`, `SP_GENERATE_ALERTS`
5. `sql/05_triggers.sql` — `TRG_AUDIT_MARKS`, `TRG_AUDIT_ATTENDANCE`
6. `sql/06_views.sql` — Operational & Power BI star-schema views
7. `sql/07_analytics_queries.sql` — `RANK()`/`DENSE_RANK()` rankings, cohort aggregates, trajectories, attendance bands
8. `sql/08_tests.sql` — PL/SQL automated rule verification block (`DBMS_OUTPUT` PASS/FAIL table)

### Phase 3 — Python Analytics, Data-Quality, Alerts & Reports
```bash
python python/reports.py
```
Runs cleaning (`clean_transform.py`), automated data-quality & 25-student verification (`data_quality.py`), analytics (`analytics.py`), alerts (`alerts.py`), and exports CSV/Excel/PDF reports + PNG charts to `reports/` and `docs/screenshots/`.

To validate Oracle batch loading without a live DB, or load into a live Oracle instance:
```bash
python python/load_to_oracle.py --dry-run
python python/load_to_oracle.py --init-schema
```

### Phase 4 — Automated Testing (`pytest`)
```bash
python -m pytest tests -v
```

### Phase 5 — Power BI Dashboard
Follow [powerbi/setup_guide.md](../powerbi/setup_guide.md) to import `data/cleaned/pbi_*.csv` (or Oracle views), apply [powerbi/theme.json](../powerbi/theme.json), add [powerbi/dax_measures.dax](../powerbi/dax_measures.dax), and build the 4 pages specified in [powerbi/dashboard_spec.md](../powerbi/dashboard_spec.md).

---

## 6. Observed Results & Verification Summary

### Data Quality & Manual Verification (`reports/data_quality_report.json`)
- **Raw Student Rows:** 587 (`12` duplicates detected -> `575` unique valid students: 550 regular + 25 manual verification)
- **Raw Academic Records Received:** 23,150
- **Invalid Records Detected:** 85 (`10` missing student IDs, `25` duplicate record keys, `20` marks > max, `18` attendance > 100%, `12` negative attendance)
- **Additional Edge Cases Tracked:** `31` missing marks rows (`INC` / `MISSING_MARKS`), `16` zero-classes-conducted rows (`0.0%` safe without division by zero)
- **Range-Corrected Records:** 50 | **Dropped (Missing ID + Duplicates):** 35 | **Final Cleaned Records:** 23,115
- **Manual Grade Verification:** **25 / 25 Passed (100% match)**

### Department Performance Snapshot (`reports/department_report.csv`)
| Department | Students | Evaluations | Avg Marks (%) | Pass Rate (%) | Avg Attendance (%) | Low Att Records (<75%) |
|---|---:|---:|---:|---:|---:|---:|
| **CSE** | 118 | 4,628 | 72.46% | 94.01% | 85.21% | 713 |
| **CE**  | 114 | 4,623 | 67.87% | 92.17% | 83.38% | 853 |
| **IT**  | 114 | 4,621 | 66.95% | 90.07% | 83.17% | 859 |
| **ME**  | 114 | 4,622 | 66.94% | 91.50% | 81.80% | 1,189 |
| **ECE** | 115 | 4,621 | 59.27% | 80.70% | 80.07% | 1,454 |

### Alerts Generated (`alerts.py`)
- **Total Alerts:** 9,773 (`5,068` attendance shortage `<75%`, `1,745` failed evaluations, `41` semester-over-semester performance declines, `374` distinct students flagged for academic support)

### Automated Test Execution (`pytest`)
- **12 / 12 tests PASSED** covering missing marks, duplicate IDs, `<75%` vs exact `75%` attendance, `>100%` attendance, `>max` marks, equal-rank ties, zero-classes guard, fail grades, 25/25 manual verification, configurable thresholds, alerts/outliers, and Oracle dry-run + SQL script completeness.

---

## 7. Diagrams & Visual Screenshots

### Database ER Diagram & Power BI Star Schema
![Oracle ER Diagram](er_diagram.png)
![Power BI Star Schema](star_schema.png)

### Generated Analytics Charts (`docs/screenshots/`)
| Department Performance | Grade Distribution |
|---|---|
| ![Department Performance](screenshots/chart_01_department_performance.png) | ![Grade Distribution](screenshots/chart_02_grade_distribution.png) |

| Attendance vs Marks Impact | Semester-over-Semester Trends |
|---|---|
| ![Attendance vs Marks](screenshots/chart_03_attendance_vs_marks.png) | ![Semester Trend](screenshots/chart_04_semester_trend.png) |

| Subject Difficulty Analysis | Automated Alerts Breakdown |
|---|---|
| ![Subject Difficulty](screenshots/chart_05_subject_difficulty.png) | ![Alerts Breakdown](screenshots/chart_06_alerts_breakdown.png) |

---

## 8. Assumptions & Environment Notes
1. **Oracle Execution Environment:** No local Oracle Database / SQL*Plus service was installed on this Windows workstation. All 8 `sql/*.sql` scripts are written for Oracle 19c/21c/23ai, and `python/load_to_oracle.py --dry-run` verified the exact typed batches (`575` students, `210` subjects, `23,115` marks, `23,115` attendance rows). Live execution against Oracle requires populating `.env` and running `load_to_oracle.py --init-schema` + `sql/08_tests.sql`.
2. **Range Correction vs Quarantine:** During ETL (`clean_transform.py`), invalid raw rows are flagged in `data_quality_report.*` and `data_quality_flagged_rows.csv` *before* cleaning; out-of-range marks (`> max`) and attendance (`< 0` or `> conducted`) are then clamped to valid bounds so cleaned datasets satisfy Oracle `CHECK` constraints while preserving missing-ID/duplicate drop counts.
3. **Pass & Eligibility Rules:** A student passes a subject when `exam_status == 'Present'`, all mark components are present, and `percentage >= PASS_MARK_PCT` (`40%`). Students with zero backlogs are ranked using `DENSE_RANK` (ties receive identical ranks).
4. **Zero Classes Conducted:** When `classes_conducted == 0`, attendance percentage safely returns `0.0%` without division-by-zero and is excluded from shortage alerts (`<75%`) so unheld classes are not misclassified as student absenteeism.
