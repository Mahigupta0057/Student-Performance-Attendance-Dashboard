# Entity-Relationship Diagram & Star Schema

## 1. Oracle Relational ER Diagram (Mermaid)

```mermaid
erDiagram
    DEPARTMENTS ||--o{ STUDENTS : "has"
    DEPARTMENTS ||--o{ SUBJECTS : "offers"
    STUDENTS ||--o{ MARKS : "earns"
    SUBJECTS ||--o{ MARKS : "assessed_in"
    STUDENTS ||--o{ ATTENDANCE : "records"
    SUBJECTS ||--o{ ATTENDANCE : "tracked_for"
    STUDENTS ||--o{ STUDENT_RESULTS : "achieves"
    SUBJECTS ||--o{ STUDENT_RESULTS : "evaluated_in"
    STUDENTS ||--o{ ALERTS : "triggers"
    SUBJECTS ||--o{ ALERTS : "associated_with"

    DEPARTMENTS {
        varchar2 dept_code PK
        varchar2 dept_name
        varchar2 hod_name
        timestamp created_at
    }
    STUDENTS {
        varchar2 student_id PK
        varchar2 name
        varchar2 dept_code FK
        number current_semester
        varchar2 class_name
        varchar2 section_code
        varchar2 email UK
        number admission_year
    }
    SUBJECTS {
        varchar2 subject_code PK
        varchar2 subject_name
        varchar2 dept_code FK
        number semester
        number credits
        number max_internal
        number max_external
        number max_assignment
        number max_practical
        number max_total_marks
    }
    MARKS {
        number mark_id PK
        varchar2 student_id FK
        varchar2 subject_code FK
        number semester
        number internal_marks
        number external_marks
        number assignment_marks
        number practical_marks
        number max_total_marks
        varchar2 exam_status
        char is_missing_marks
        number total_marks
        number percentage
    }
    ATTENDANCE {
        number attendance_id PK
        varchar2 student_id FK
        varchar2 subject_code FK
        number semester
        number classes_conducted
        number classes_attended
        number attendance_pct
    }
    STUDENT_RESULTS {
        number result_id PK
        varchar2 student_id FK
        varchar2 subject_code FK
        number semester
        number total_marks
        number max_total_marks
        number percentage
        varchar2 grade_code
        number grade_points
        varchar2 result_status
        number attendance_pct
        varchar2 performance_category
    }
    GRADE_SCALE {
        number grade_id PK
        varchar2 grade_code UK
        number min_pct
        number max_pct
        number grade_points
        varchar2 description
        char is_passing
    }
    CONFIG_THRESHOLDS {
        varchar2 threshold_key PK
        number threshold_value
        varchar2 unit
        varchar2 description
    }
    AUDIT_LOG {
        number audit_id PK
        varchar2 table_name
        varchar2 operation_type
        varchar2 record_key
        clob old_values
        clob new_values
        varchar2 changed_by
        timestamp changed_at
    }
    ALERTS {
        number alert_id PK
        varchar2 student_id FK
        varchar2 subject_code FK
        number semester
        varchar2 alert_type
        varchar2 severity
        number metric_value
        number threshold_value
        varchar2 alert_message
    }
```

![Oracle Relational ER Diagram](er_diagram.png)

## 2. Power BI Star Schema (Mermaid)

```mermaid
erDiagram
    DIM_DEPARTMENT ||--o{ FACT_ACADEMIC_PERFORMANCE : "dept_code"
    DIM_STUDENT ||--o{ FACT_ACADEMIC_PERFORMANCE : "student_id"
    DIM_SUBJECT ||--o{ FACT_ACADEMIC_PERFORMANCE : "subject_code"
    DIM_SEMESTER ||--o{ FACT_ACADEMIC_PERFORMANCE : "semester"

    DIM_DEPARTMENT {
        string dept_code PK
        string dept_name
    }
    DIM_STUDENT {
        string student_id PK
        string name
        string dept_code
        string class_name
        string section_code
    }
    DIM_SUBJECT {
        string subject_code PK
        string subject_name
        string dept_code
        int semester
        int credits
        float max_total_marks
    }
    DIM_SEMESTER {
        int semester PK
        string semester_label
    }
    FACT_ACADEMIC_PERFORMANCE {
        int result_id PK
        string student_id FK
        string dept_code FK
        string subject_code FK
        int semester FK
        float total_marks
        float percentage
        string grade
        float grade_points
        string result_status
        int classes_conducted
        int classes_attended
        float attendance_pct
        bool is_low_attendance
        bool is_pass
    }
```

![Power BI Star Schema Diagram](star_schema.png)
