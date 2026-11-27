# Student Academic Performance Analytics System — Master Checklist

> Updated after Phase 1–6 execution and verification.

## Phase 0: Project Setup & Architecture
- [x] Directory structure created (`data/`, `sql/`, `python/`, `tests/`, `powerbi/`, `reports/`, `docs/`)
- [x] `requirements.txt` and `.env.example` created
- [x] Configurable thresholds module (`python/config.py`) implemented

## Phase 1: Synthetic Data Generation
- [x] Seeded, reproducible generator (`python/generate_data.py`, `RANDOM_SEED=42`)
- [x] 500+ students (550 regular + 25 manual = 575 unique), 5 departments, 6 semesters, 6-8 subjects per semester (210 subjects), classes/sections (`A`, `B`, `C`)
- [x] All required columns: `student_id`, `name`, `department`, `semester`, `class`, `section`, subject allocation, marks (`internal`, `external`, `assignment`, `practical`, max marks), attendance (`classes_conducted`, `classes_attended`), `exam_status` (`Present`/`Absent`)
- [x] Dirty data injected: duplicate student IDs (12 + 25 records), missing marks (30), marks > maximum (20), attendance > 100% (18), negative attendance (12), zero classes conducted (15), missing student IDs (10), absent students, ties in marks, students at exactly 75% attendance
- [x] 25 manually verified students in `data/manual_verification.csv` with expected grades
- [x] Phase 1 executed and verified (`23,150` raw records generated)

## Phase 2: Oracle SQL / PL-SQL
- [x] `sql/01_schema.sql`: `STUDENTS`, `SUBJECTS`, `MARKS`, `ATTENDANCE`, `DEPARTMENTS`, `GRADE_SCALE`, `CONFIG_THRESHOLDS`, `STUDENT_RESULTS`, `AUDIT_LOG`, `ALERTS`
- [x] `sql/02_constraints.sql`: PK, FK, CHECK, NOT NULL, UNIQUE (`CHK_MARKS_LE_MAX`, `CHK_ATT_LE_CONDUCTED`, `CHK_ATT_ATTENDED_NONNEG`, etc.)
- [x] `sql/03_functions.sql`: `FN_ATTENDANCE_PCT` (zero-class safe), `FN_GET_GRADE`, `FN_GET_THRESHOLD`, `FN_GET_GRADE_POINTS`, `FN_PERF_CATEGORY`
- [x] `sql/04_procedures.sql`: `SP_CALCULATE_RESULTS` (dynamic `GRADE_SCALE`, pass/fail, absent/missing handling), `SP_UPSERT_MARK_AND_ATTENDANCE` (SAVEPOINT/COMMIT/ROLLBACK), `SP_GENERATE_ALERTS`
- [x] `sql/05_triggers.sql`: `TRG_AUDIT_MARKS` and `TRG_AUDIT_ATTENDANCE` (INSERT/UPDATE/DELETE)
- [x] `sql/06_views.sql`: `VW_STUDENT_RESULTS`, `VW_ATTENDANCE_SHORTAGE`, `VW_TOPPERS`, `VW_FAILED_STUDENTS`, `VW_GRADE_DISTRIBUTION`, plus Power BI star-schema views
- [x] `sql/07_analytics_queries.sql`: `RANK()`/`DENSE_RANK()` overall rank, top 10, dept/subject toppers, tie handling, lowest performer, rank comparison across semesters (`LAG`), all aggregates (dept/class/subject avg, pass %, grade dist, difficulty, backlog, failure, perf category, improvement/decline, attendance bands `>90%`, `75-90%`, `<75%`), configurable alert queries
- [x] `sql/08_tests.sql`: Oracle PL/SQL verification test script covering all rules with `DBMS_OUTPUT` PASS/FAIL summary table
- [x] Phase 2 scripts verified structurally and via `load_to_oracle.py --dry-run` (live DB execution pending Oracle instance connection via `.env`)

## Phase 3: Python Analytics Pipeline
- [x] `python/config.py`: `.env` loading, configurable institutional thresholds, grade scale, logging
- [x] `python/data_quality.py`: checks for duplicate IDs, marks > max, attendance > conducted, negative attendance, zero classes, missing IDs/marks; outputs Data-Quality Report (`23,150` received, `23,065` valid, `85` invalid, `37` dup rows, `50` corrected) + `25/25` manual verification match
- [x] `python/clean_transform.py`: `read_csv`, `dropna`, `drop_duplicates`, `pd.merge`, safe attendance & percentage, grade mapping, ranking with ties, IQR/z-score outlier detection, cleaned + Power BI CSV exports
- [x] `python/analytics.py`: groupby/agg summaries, RANK/tie handling, dept/class/subject averages, pass %, difficulty, backlog, improvement/decline, attendance bands
- [x] `python/alerts.py`: configurable alerts (low attendance `<75%`, critical `<60%`, academic warning, excellent `>90%`, missing marks, absent, performance decline, subject warning, academic support list)
- [x] `python/load_to_oracle.py`: `oracledb` connection via `.env` with transactional commit/rollback and `--dry-run`
- [x] `python/reports.py`: CSV + Excel + PDF reports + 6 Matplotlib/Seaborn charts in `reports/` and `docs/screenshots/`
- [x] Phase 3 pipeline executed end-to-end and verified

## Phase 4: Automated Testing
- [x] `tests/test_analytics_system.py` & `tests/conftest.py`: pytest suite covering all required test scenarios + configurable thresholds + PASS/FAIL summary table
- [x] `sql/08_tests.sql`: Oracle PL/SQL parity verification tests
- [x] All `12/12` pytest tests executed and passing

## Phase 5: Power BI Artifacts
- [x] Export-ready CSVs (`data/cleaned/pbi_*.csv`) & Oracle views (`sql/06_views.sql`)
- [x] `powerbi/star_schema.md`: Star schema data model description
- [x] `powerbi/dax_measures.dax`: Complete DAX measures library
- [x] `powerbi/theme.json`: Custom Power BI theme JSON
- [x] `powerbi/dashboard_spec.md` & `powerbi/setup_guide.md`: 4-page visual-by-visual specification & step-by-step build guide (slicers, drill-down, drill-through, tooltips, conditional formatting, dynamic titles, bookmarks, export)

## Phase 6: Documentation & Final Verification
- [x] `docs/README.md`: Overview, tech stack, setup, run instructions, screenshots, results, assumptions
- [x] `docs/er_diagram.md`, `docs/er_diagram.png`, `docs/star_schema.png`
- [x] `docs/kpi_documentation.md`: Definition + formula for every KPI
- [x] `docs/data_dictionary.md`: Complete table & CSV column dictionary
- [x] `docs/demo_script.md`: Demo video script/storyboard
- [x] `docs/screenshots/`: 6 analytical charts populated
- [x] Final `CHECKLIST.md` mapped with file/query references and verified

---

## Feature-to-Implementation Traceability Matrix

| Prompt Requirement | Implementing File(s) / Symbol(s) / Query |
|---|---|
| Seeded synthetic data (550+ students, 5 depts, 6 sems, 6-8 subjects) | `python/generate_data.py` (`SUBJECT_TEMPLATES`, `generate_students`, `generate_academic_records`) |
| Dirty data injections & 25 manually verified students | `python/generate_data.py` (`inject_dirty_data`, `build_manual_verification_cases`), `data/manual_verification.csv` |
| Oracle tables, PK/FK/CHECK/UNIQUE/NOT NULL constraints | `sql/01_schema.sql`, `sql/02_constraints.sql` (`CHK_MARKS_LE_MAX`, `CHK_ATT_LE_CONDUCTED`, etc.) |
| Safe attendance % function (no zero-divide) | `sql/03_functions.sql` (`FN_ATTENDANCE_PCT`), `python/config.py` (`compute_attendance_pct`) |
| Configurable grade calculation SP & thresholds | `sql/01_schema.sql` (`GRADE_SCALE`, `CONFIG_THRESHOLDS`), `sql/04_procedures.sql` (`SP_CALCULATE_RESULTS`), `python/config.py` (`ThresholdConfig`, `map_grade`) |
| Audit triggers on MARKS & ATTENDANCE | `sql/05_triggers.sql` (`TRG_AUDIT_MARKS`, `TRG_AUDIT_ATTENDANCE`) |
| Transactional loading (commit/rollback/exception) | `sql/04_procedures.sql` (`SP_UPSERT_MARK_AND_ATTENDANCE`), `python/load_to_oracle.py` (`load_all_to_oracle`) |
| Analytical Views (results, shortage, toppers, failed, grades) | `sql/06_views.sql` (`VW_STUDENT_RESULTS`, `VW_ATTENDANCE_SHORTAGE`, `VW_TOPPERS`, `VW_FAILED_STUDENTS`, `VW_GRADE_DISTRIBUTION`) |
| RANK/DENSE_RANK, ties, toppers, lowest, sem rank delta | `sql/07_analytics_queries.sql` (Queries 1–5), `python/analytics.py` (`compute_student_overall_summary`, `compute_toppers_and_lowest`) |
| Aggregates, difficulty, backlogs, trajectories, attendance bands | `sql/07_analytics_queries.sql` (Queries 6–12), `python/analytics.py` |
| Configurable Alerting (`<75%`, `<60%`, fail, `>90%`, missing, absent, decline) | `sql/04_procedures.sql` (`SP_GENERATE_ALERTS`), `sql/07_analytics_queries.sql` (Query 13), `python/alerts.py` (`generate_alerts`) |
| Data-Quality Checker & 25-student verification report | `python/data_quality.py` (`inspect_records_quality`, `verify_manual_students`, `build_data_quality_report`) |
| Cleaning, merging, IQR/Z-score outliers, CSV/Excel/PDF/PNG | `python/clean_transform.py` (`detect_outliers`), `python/reports.py` (`generate_all_reports`, `generate_charts`, `generate_pdf_summary`) |
| Pytest & SQL test suites + PASS/FAIL table | `tests/test_analytics_system.py`, `tests/conftest.py`, `sql/08_tests.sql` |
| Power BI 4-page spec, star schema, DAX, theme, interactivity | `powerbi/star_schema.md`, `powerbi/dax_measures.dax`, `powerbi/theme.json`, `powerbi/dashboard_spec.md`, `powerbi/setup_guide.md` |
| Full Documentation & Visual Diagrams | `docs/README.md`, `docs/er_diagram.md`, `docs/er_diagram.png`, `docs/star_schema.png`, `docs/kpi_documentation.md`, `docs/data_dictionary.md`, `docs/demo_script.md` |
