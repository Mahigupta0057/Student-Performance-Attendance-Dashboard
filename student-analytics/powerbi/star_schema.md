# Power BI Star Schema Data Model

## Data Sources (Ready to Connect)
Connect Power BI Desktop to **either**:
1. **Export-Ready CSVs** (`data/cleaned/pbi_*.csv`):
   - `pbi_fact_academic_performance.csv`
   - `pbi_dim_department.csv`
   - `pbi_dim_student.csv`
   - `pbi_dim_subject.csv`
   - `pbi_dim_semester.csv`
2. **Oracle Database Views** (`sql/06_views.sql`):
   - `VW_FACT_ACADEMIC_PERFORMANCE`
   - `VW_DIM_DEPARTMENT`
   - `VW_DIM_STUDENT`
   - `VW_DIM_SUBJECT`

## Star Schema Architecture

```
                 +----------------------+
                 |  pbi_dim_department  |
                 |----------------------|
                 | PK: dept_code        |
                 |     dept_name        |
                 |     hod_name         |
                 +----------+-----------+
                            | 1
                            |
                            | *
+-------------------+  1    |    *  +----------------------------------+  *    1  +-------------------+
|  pbi_dim_student  +-------+-------+ pbi_fact_academic_performance    +---------+  pbi_dim_subject  |
|-------------------|               |----------------------------------|         |-------------------|
| PK: student_id    |               | PK: result_id                    |         | PK: subject_code  |
|     student_name  |               | FK: student_id                   |         |     subject_name  |
|     dept_code     |               | FK: dept_code                    |         |     dept_code     |
|     class_name    |               | FK: subject_code                 |         |     semester      |
|     section_code  |               | FK: semester                     |         |     credits       |
|     current_sem   |               |     internal/external/asg/prac   |         |     max_total     |
+-------------------+               |     total_marks, percentage      |         +-------------------+
                                    |     grade, grade_points          |
                                    |     result_status                |
                                    |     classes_conducted/attended   |
                                    |     attendance_pct               |
                                    |     is_low_attendance, is_pass   |
                                    +----------------+-----------------+
                                                     | *
                                                     |
                                                     | 1
                                            +--------+---------+
                                            | pbi_dim_semester |
                                            |------------------|
                                            | PK: semester     |
                                            |     semester_lbl |
                                            +------------------+
```

## Model Relationships
| From Table (Many) | From Column | To Table (One) | To Column | Cardinality | Cross-Filter | Active |
|---|---|---|---|---|---|---|
| `pbi_fact_academic_performance` | `student_id` | `pbi_dim_student` | `student_id` | Many-to-One (`*:1`) | Single | Yes |
| `pbi_fact_academic_performance` | `subject_code` | `pbi_dim_subject` | `subject_code` | Many-to-One (`*:1`) | Single | Yes |
| `pbi_fact_academic_performance` | `dept_code` | `pbi_dim_department` | `dept_code` | Many-to-One (`*:1`) | Single | Yes |
| `pbi_fact_academic_performance` | `semester` | `pbi_dim_semester` | `semester` | Many-to-One (`*:1`) | Single | Yes |

> **Design Note:** Keep relationships between `pbi_dim_student -> pbi_dim_department` and `pbi_dim_subject -> pbi_dim_department` inactive or omitted to avoid ambiguous filter propagation paths in Power BI; let `pbi_dim_department` filter `pbi_fact_academic_performance` directly.

## Drill-Down Hierarchy
Create a custom hierarchy in `pbi_fact_academic_performance` (or bridge columns) for **College > Department > Semester > Subject**:
1. Level 1: `College` (Constant `"All Engineering Departments"` calculated column on `pbi_dim_department`)
2. Level 2: `dept_name` (`pbi_dim_department`)
3. Level 3: `semester_label` (`pbi_dim_semester`)
4. Level 4: `subject_name` (`pbi_dim_subject`)
