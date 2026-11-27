# Data Dictionary

## 1. Raw Input Datasets (`data/raw/`)

### `students_raw.csv`
| Column | Type | Description | Constraints / Notes |
|---|---|---|---|
| `student_id` | String | Unique student identifier (e.g. `STU1001`, `MAN001`) | Raw contains deliberate duplicates |
| `name` | String | Student full name | Non-empty |
| `department` | String | Department code (`CSE`, `ECE`, `ME`, `CE`, `IT`) | FK to `DEPARTMENTS` |
| `current_semester` | Integer | Active semester (`1`–`6`) | Range `1..8` |
| `class` | String | Class cohort label (e.g. `CSE-A`) | Derived from dept + section |
| `section` | String | Section (`A`, `B`, `C`) | Non-null |
| `email` | String | University email address | Unique in cleaned table |
| `admission_year` | Integer | Admission cohort year (`2023`) | 4-digit year |

### `academic_records_raw.csv`
| Column | Type | Description |
|---|---|---|
| `student_id` | String | Student ID (deliberately missing in 10 raw rows) |
| `semester` | Integer | Academic semester (`1`–`6`) |
| `subject_code` | String | Subject identifier (e.g. `CSE101`) |
| `internal_marks` | Float | Internal assessment score (0 to `max_internal`) |
| `external_marks` | Float | End-semester exam score (0 to `max_external`) |
| `assignment_marks` | Float | Assignment component score (0 to `max_assignment`) |
| `practical_marks` | Float | Practical/lab component score (0 to `max_practical`) |
| `max_internal..max_total_marks` | Integer | Component maximums and total max (`100` or `150`) |
| `classes_conducted` | Integer | Total classes held (`0` injected for zero-division testing) |
| `classes_attended` | Integer | Classes attended (raw contains negative & `> conducted` anomalies) |
| `exam_status` | String | `Present` or `Absent` |

---

## 2. Oracle Database Tables (`sql/01_schema.sql`)

| Table | Primary Key | Key Foreign / Unique Keys | Purpose |
|---|---|---|---|
| `DEPARTMENTS` | `dept_code` | — | Academic department master |
| `CONFIG_THRESHOLDS` | `threshold_key` | — | Configurable rule thresholds (no hardcoded constants) |
| `GRADE_SCALE` | `grade_id` | `UQ_GRADE_SCALE_CODE (grade_code)` | Configurable percentage-to-grade bands |
| `STUDENTS` | `student_id` | `FK_STUDENTS_DEPT`, `UQ_STUDENTS_EMAIL` | Cleaned student profiles |
| `SUBJECTS` | `subject_code` | `FK_SUBJECTS_DEPT` | Subject catalog & max mark components |
| `MARKS` | `mark_id` | `FK_MARKS_STUDENT`, `FK_MARKS_SUBJECT`, `UQ_MARKS_STU_SUB_SEM` | Cleaned subject marks (`CHK_MARKS_LE_MAX`, `CHK_MARKS_NONNEG`) |
| `ATTENDANCE` | `attendance_id` | `FK_ATT_STUDENT`, `FK_ATT_SUBJECT`, `UQ_ATT_STU_SUB_SEM` | Subject attendance (`CHK_ATT_LE_CONDUCTED`, `CHK_ATT_CONDUCTED_NONNEG`) |
| `STUDENT_RESULTS` | `result_id` | `FK_RES_STUDENT`, `FK_RES_SUBJECT`, `UQ_RES_STU_SUB_SEM` | Computed grades, status, performance category |
| `AUDIT_LOG` | `audit_id` | — | DML audit trail populated by triggers |
| `ALERTS` | `alert_id` | `FK_ALERTS_STUDENT`, `FK_ALERTS_SUBJECT` | Threshold-driven academic & attendance alerts |

---

## 3. Cleaned & Power BI Star-Schema CSVs (`data/cleaned/`)

| File | Grain | Key Columns |
|---|---|---|
| `pbi_fact_academic_performance.csv` | 1 row per `(student_id, subject_code, semester)` | `result_id`, FKs, marks components, `percentage`, `grade`, `result_status`, `attendance_pct`, boolean flags |
| `pbi_dim_student.csv` | 1 row per `student_id` | `student_id`, `name`, `dept_code`, `class_name`, `section_code` |
| `pbi_dim_subject.csv` | 1 row per `subject_code` | `subject_code`, `subject_name`, `dept_code`, `semester`, `credits`, `max_total_marks` |
| `pbi_dim_department.csv` | 1 row per `dept_code` | `dept_code`, `dept_name` |
| `pbi_dim_semester.csv` | 1 row per `semester` | `semester`, `semester_label` |
| `outliers_detected.csv` | Statistical score outliers | `is_outlier_iqr`, `is_outlier_zscore`, `z_score` |
