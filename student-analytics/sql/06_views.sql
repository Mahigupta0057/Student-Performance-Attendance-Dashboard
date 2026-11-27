-- ============================================================================
-- 06_views.sql
-- Operational Analytical Views & Power BI Star-Schema Views
-- ============================================================================

-- 1. Student Result View (Subject-level complete view)
CREATE OR REPLACE VIEW VW_STUDENT_RESULTS AS
SELECT
    s.student_id,
    s.name AS student_name,
    s.dept_code,
    d.dept_name,
    s.class_name,
    s.section_code,
    r.semester,
    r.subject_code,
    sub.subject_name,
    sub.credits,
    m.internal_marks,
    m.external_marks,
    m.assignment_marks,
    m.practical_marks,
    r.total_marks,
    r.max_total_marks,
    r.percentage,
    r.grade_code,
    r.grade_points,
    r.result_status,
    a.classes_conducted,
    a.classes_attended,
    r.attendance_pct,
    r.performance_category,
    DENSE_RANK() OVER (PARTITION BY r.semester, r.subject_code ORDER BY r.percentage DESC NULLS LAST) AS subject_rank,
    DENSE_RANK() OVER (PARTITION BY r.semester, s.dept_code ORDER BY r.percentage DESC NULLS LAST) AS dept_subject_rank
FROM STUDENT_RESULTS r
JOIN STUDENTS s ON r.student_id = s.student_id
JOIN DEPARTMENTS d ON s.dept_code = d.dept_code
JOIN SUBJECTS sub ON r.subject_code = sub.subject_code
LEFT JOIN MARKS m ON r.student_id = m.student_id AND r.subject_code = m.subject_code AND r.semester = m.semester
LEFT JOIN ATTENDANCE a ON r.student_id = a.student_id AND r.subject_code = a.subject_code AND r.semester = a.semester;

-- 2. Attendance Shortage View (strictly < ATTENDANCE_MIN_PCT; 75% exact NOT flagged)
CREATE OR REPLACE VIEW VW_ATTENDANCE_SHORTAGE AS
SELECT
    a.student_id,
    s.name AS student_name,
    s.dept_code,
    s.class_name,
    s.section_code,
    a.semester,
    a.subject_code,
    sub.subject_name,
    a.classes_conducted,
    a.classes_attended,
    a.attendance_pct,
    FN_GET_THRESHOLD('ATTENDANCE_MIN_PCT', 75) AS required_threshold_pct,
    CASE
        WHEN a.attendance_pct < FN_GET_THRESHOLD('ATTENDANCE_CRITICAL_PCT', 60) THEN 'CRITICAL'
        ELSE 'LOW'
    END AS shortage_severity
FROM ATTENDANCE a
JOIN STUDENTS s ON a.student_id = s.student_id
JOIN SUBJECTS sub ON a.subject_code = sub.subject_code
WHERE a.classes_conducted > 0
  AND a.attendance_pct < FN_GET_THRESHOLD('ATTENDANCE_MIN_PCT', 75);

-- 3. Topper View (Overall, Department-wise, and Semester-wise Toppers using DENSE_RANK)
CREATE OR REPLACE VIEW VW_TOPPERS AS
WITH stu_sem_agg AS (
    SELECT
        s.student_id,
        s.name AS student_name,
        s.dept_code,
        s.class_name,
        r.semester,
        COUNT(*) AS subjects_count,
        SUM(r.total_marks) AS total_marks_obtained,
        SUM(r.max_total_marks) AS total_max_marks,
        ROUND(AVG(r.percentage), 2) AS avg_percentage,
        ROUND(AVG(r.attendance_pct), 2) AS avg_attendance_pct,
        SUM(CASE WHEN r.result_status IN ('FAIL', 'ABSENT') THEN 1 ELSE 0 END) AS failed_subjects
    FROM STUDENT_RESULTS r
    JOIN STUDENTS s ON r.student_id = s.student_id
    WHERE r.percentage IS NOT NULL
    GROUP BY s.student_id, s.name, s.dept_code, s.class_name, r.semester
),
ranked AS (
    SELECT
        t.*,
        DENSE_RANK() OVER (PARTITION BY semester ORDER BY avg_percentage DESC) AS overall_sem_rank,
        DENSE_RANK() OVER (PARTITION BY semester, dept_code ORDER BY avg_percentage DESC) AS dept_sem_rank
    FROM stu_sem_agg t
    WHERE failed_subjects = 0
)
SELECT *
  FROM ranked
 WHERE overall_sem_rank <= 10 OR dept_sem_rank = 1;

-- 4. Failed-Student View (Students with FAIL, ABSENT, or MISSING_MARKS)
CREATE OR REPLACE VIEW VW_FAILED_STUDENTS AS
SELECT
    r.student_id,
    s.name AS student_name,
    s.dept_code,
    s.class_name,
    s.section_code,
    r.semester,
    r.subject_code,
    sub.subject_name,
    r.total_marks,
    r.max_total_marks,
    r.percentage,
    r.grade_code,
    r.result_status,
    r.attendance_pct
FROM STUDENT_RESULTS r
JOIN STUDENTS s ON r.student_id = s.student_id
JOIN SUBJECTS sub ON r.subject_code = sub.subject_code
WHERE r.result_status IN ('FAIL', 'ABSENT', 'MISSING_MARKS');

-- 5. Grade Distribution View
CREATE OR REPLACE VIEW VW_GRADE_DISTRIBUTION AS
SELECT
    s.dept_code,
    r.semester,
    r.grade_code,
    COUNT(*) AS student_subject_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY s.dept_code, r.semester), 2) AS pct_share
FROM STUDENT_RESULTS r
JOIN STUDENTS s ON r.student_id = s.student_id
GROUP BY s.dept_code, r.semester, r.grade_code;

-- ============================================================================
-- Power BI Star-Schema Views
-- ============================================================================

CREATE OR REPLACE VIEW VW_DIM_DEPARTMENT AS
SELECT dept_code, dept_name, hod_name FROM DEPARTMENTS;

CREATE OR REPLACE VIEW VW_DIM_STUDENT AS
SELECT student_id, name AS student_name, dept_code, current_semester, class_name, section_code, email, admission_year
FROM STUDENTS;

CREATE OR REPLACE VIEW VW_DIM_SUBJECT AS
SELECT subject_code, subject_name, dept_code, semester, credits, max_total_marks
FROM SUBJECTS;

CREATE OR REPLACE VIEW VW_FACT_ACADEMIC_PERFORMANCE AS
SELECT
    r.result_id,
    r.student_id,
    s.dept_code,
    r.subject_code,
    r.semester,
    m.internal_marks,
    m.external_marks,
    m.assignment_marks,
    m.practical_marks,
    r.total_marks,
    r.max_total_marks,
    r.percentage,
    r.grade_code,
    r.grade_points,
    r.result_status,
    a.classes_conducted,
    a.classes_attended,
    r.attendance_pct,
    r.performance_category,
    CASE WHEN a.classes_conducted > 0 AND r.attendance_pct < FN_GET_THRESHOLD('ATTENDANCE_MIN_PCT', 75) THEN 1 ELSE 0 END AS is_low_attendance,
    CASE WHEN r.result_status = 'PASS' THEN 1 ELSE 0 END AS is_pass
FROM STUDENT_RESULTS r
JOIN STUDENTS s ON r.student_id = s.student_id
LEFT JOIN MARKS m ON r.student_id = m.student_id AND r.subject_code = m.subject_code AND r.semester = m.semester
LEFT JOIN ATTENDANCE a ON r.student_id = a.student_id AND r.subject_code = a.subject_code AND r.semester = a.semester;
