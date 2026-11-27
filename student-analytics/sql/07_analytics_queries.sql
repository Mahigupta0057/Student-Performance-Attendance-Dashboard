-- ============================================================================
-- 07_analytics_queries.sql
-- Comprehensive Oracle SQL Analytic Queries, Aggregations, and Threshold Alerts
-- ============================================================================

-- 1. OVERALL STUDENT RANKING & TOP 10 (with DENSE_RANK & RANK tie handling)
WITH stu_overall AS (
    SELECT
        s.student_id,
        s.name,
        s.dept_code,
        s.class_name,
        COUNT(*) AS subjects_taken,
        SUM(r.total_marks) AS sum_marks,
        SUM(r.max_total_marks) AS sum_max_marks,
        ROUND(AVG(r.percentage), 2) AS overall_avg_pct,
        ROUND(AVG(r.attendance_pct), 2) AS overall_avg_att,
        SUM(CASE WHEN r.result_status IN ('FAIL', 'ABSENT') THEN 1 ELSE 0 END) AS backlog_count
    FROM STUDENT_RESULTS r
    JOIN STUDENTS s ON r.student_id = s.student_id
    WHERE r.percentage IS NOT NULL
    GROUP BY s.student_id, s.name, s.dept_code, s.class_name
),
ranked AS (
    SELECT
        o.*,
        RANK() OVER (ORDER BY overall_avg_pct DESC) AS std_rank_with_gaps,
        DENSE_RANK() OVER (ORDER BY overall_avg_pct DESC) AS dense_overall_rank
    FROM stu_overall o
    WHERE backlog_count = 0
)
SELECT *
  FROM ranked
 WHERE dense_overall_rank <= 10
 ORDER BY dense_overall_rank, student_id;

-- 2. DEPARTMENT-WISE TOPPERS (DENSE_RANK handles ties equitably)
WITH dept_scores AS (
    SELECT
        s.dept_code,
        s.student_id,
        s.name,
        s.class_name,
        ROUND(AVG(r.percentage), 2) AS overall_avg_pct,
        SUM(CASE WHEN r.result_status IN ('FAIL', 'ABSENT') THEN 1 ELSE 0 END) AS backlogs
    FROM STUDENT_RESULTS r
    JOIN STUDENTS s ON r.student_id = s.student_id
    WHERE r.percentage IS NOT NULL
    GROUP BY s.dept_code, s.student_id, s.name, s.class_name
),
dept_ranked AS (
    SELECT
        d.*,
        DENSE_RANK() OVER (PARTITION BY dept_code ORDER BY overall_avg_pct DESC) AS dept_rank
    FROM dept_scores d
    WHERE backlogs = 0
)
SELECT *
  FROM dept_ranked
 WHERE dept_rank <= 3
 ORDER BY dept_code, dept_rank, student_id;

-- 3. SUBJECT-WISE TOPPERS (Including Tie Handling Demo)
WITH sub_ranked AS (
    SELECT
        r.semester,
        r.subject_code,
        sub.subject_name,
        r.student_id,
        s.name,
        s.dept_code,
        r.total_marks,
        r.percentage,
        RANK() OVER (PARTITION BY r.semester, r.subject_code ORDER BY r.percentage DESC) AS rank_pos,
        DENSE_RANK() OVER (PARTITION BY r.semester, r.subject_code ORDER BY r.percentage DESC) AS dense_rank_pos
    FROM STUDENT_RESULTS r
    JOIN STUDENTS s ON r.student_id = s.student_id
    JOIN SUBJECTS sub ON r.subject_code = sub.subject_code
    WHERE r.percentage IS NOT NULL
)
SELECT *
  FROM sub_ranked
 WHERE dense_rank_pos = 1
 ORDER BY semester, subject_code, student_id;

-- 4. LOWEST PERFORMERS (Bottom 10 students by overall average percentage)
WITH stu_avg AS (
    SELECT
        s.student_id,
        s.name,
        s.dept_code,
        ROUND(AVG(r.percentage), 2) AS overall_avg_pct,
        SUM(CASE WHEN r.result_status IN ('FAIL', 'ABSENT') THEN 1 ELSE 0 END) AS backlog_count
    FROM STUDENT_RESULTS r
    JOIN STUDENTS s ON r.student_id = s.student_id
    WHERE r.percentage IS NOT NULL
    GROUP BY s.student_id, s.name, s.dept_code
)
SELECT *
  FROM (
      SELECT a.*,
             DENSE_RANK() OVER (ORDER BY overall_avg_pct ASC) AS lowest_rank
        FROM stu_avg a
  )
 WHERE lowest_rank <= 10
 ORDER BY lowest_rank, student_id;

-- 5. RANK COMPARISON ACROSS SEMESTERS (Current vs Previous Semester Rank & Score)
WITH sem_scores AS (
    SELECT
        r.student_id,
        s.name,
        s.dept_code,
        r.semester,
        ROUND(AVG(r.percentage), 2) AS sem_avg_pct,
        DENSE_RANK() OVER (PARTITION BY r.semester, s.dept_code ORDER BY AVG(r.percentage) DESC) AS dept_sem_rank
    FROM STUDENT_RESULTS r
    JOIN STUDENTS s ON r.student_id = s.student_id
    WHERE r.percentage IS NOT NULL
    GROUP BY r.student_id, s.name, s.dept_code, r.semester
)
SELECT
    student_id,
    name,
    dept_code,
    semester,
    sem_avg_pct,
    LAG(sem_avg_pct) OVER (PARTITION BY student_id ORDER BY semester) AS prev_sem_avg_pct,
    ROUND(sem_avg_pct - LAG(sem_avg_pct) OVER (PARTITION BY student_id ORDER BY semester), 2) AS pct_change,
    dept_sem_rank,
    LAG(dept_sem_rank) OVER (PARTITION BY student_id ORDER BY semester) AS prev_dept_sem_rank,
    (LAG(dept_sem_rank) OVER (PARTITION BY student_id ORDER BY semester) - dept_sem_rank) AS rank_improvement
FROM sem_scores
ORDER BY student_id, semester;

-- 6. DEPARTMENT-WISE & CLASS-WISE AGGREGATES + PASS PERCENTAGE
SELECT
    s.dept_code,
    d.dept_name,
    s.class_name,
    COUNT(*) AS total_evaluations,
    ROUND(AVG(r.percentage), 2) AS avg_percentage,
    ROUND(AVG(r.attendance_pct), 2) AS avg_attendance_pct,
    SUM(CASE WHEN r.result_status = 'PASS' THEN 1 ELSE 0 END) AS pass_count,
    SUM(CASE WHEN r.result_status = 'FAIL' THEN 1 ELSE 0 END) AS fail_count,
    SUM(CASE WHEN r.result_status = 'ABSENT' THEN 1 ELSE 0 END) AS absent_count,
    ROUND(SUM(CASE WHEN r.result_status = 'PASS' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS pass_percentage
FROM STUDENT_RESULTS r
JOIN STUDENTS s ON r.student_id = s.student_id
JOIN DEPARTMENTS d ON s.dept_code = d.dept_code
GROUP BY s.dept_code, d.dept_name, s.class_name
ORDER BY s.dept_code, s.class_name;

-- 7. GRADE DISTRIBUTION
SELECT
    s.dept_code,
    r.grade_code,
    COUNT(*) AS total_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY s.dept_code), 2) AS dept_grade_pct
FROM STUDENT_RESULTS r
JOIN STUDENTS s ON r.student_id = s.student_id
GROUP BY s.dept_code, r.grade_code
ORDER BY s.dept_code, r.grade_code;

-- 8. SUBJECT-WISE AVERAGE & SUBJECT DIFFICULTY ANALYSIS (Low Class Averages)
SELECT
    sub.dept_code,
    sub.semester,
    sub.subject_code,
    sub.subject_name,
    COUNT(*) AS enrolled_count,
    ROUND(AVG(r.percentage), 2) AS subject_avg_pct,
    ROUND(STDDEV(r.percentage), 2) AS subject_stddev_pct,
    ROUND(SUM(CASE WHEN r.result_status = 'PASS' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS subject_pass_pct,
    CASE
        WHEN AVG(r.percentage) < FN_GET_THRESHOLD('LOW_SUBJECT_AVG_PCT', 55) THEN 'HIGH_DIFFICULTY'
        WHEN AVG(r.percentage) < 70 THEN 'MODERATE_DIFFICULTY'
        ELSE 'NORMAL'
    END AS difficulty_rating
FROM STUDENT_RESULTS r
JOIN SUBJECTS sub ON r.subject_code = sub.subject_code
GROUP BY sub.dept_code, sub.semester, sub.subject_code, sub.subject_name
ORDER BY subject_avg_pct ASC;

-- 9. BACKLOG & FAILURE ANALYSIS
SELECT
    s.student_id,
    s.name,
    s.dept_code,
    s.class_name,
    COUNT(CASE WHEN r.result_status = 'FAIL' THEN 1 END) AS failed_subjects,
    COUNT(CASE WHEN r.result_status = 'ABSENT' THEN 1 END) AS absent_subjects,
    COUNT(CASE WHEN r.result_status IN ('FAIL', 'ABSENT') THEN 1 END) AS total_backlogs,
    LISTAGG(CASE WHEN r.result_status IN ('FAIL', 'ABSENT') THEN r.subject_code || '(S' || r.semester || ')' END, ', ')
        WITHIN GROUP (ORDER BY r.semester, r.subject_code) AS backlog_subjects
FROM STUDENT_RESULTS r
JOIN STUDENTS s ON r.student_id = s.student_id
GROUP BY s.student_id, s.name, s.dept_code, s.class_name
HAVING COUNT(CASE WHEN r.result_status IN ('FAIL', 'ABSENT') THEN 1 END) > 0
ORDER BY total_backlogs DESC, s.dept_code, s.student_id;

-- 10. PERFORMANCE CATEGORIZATION (Excellent / Good / Average / Poor)
SELECT
    s.dept_code,
    r.performance_category,
    COUNT(*) AS record_count,
    ROUND(AVG(r.percentage), 2) AS category_avg_pct,
    ROUND(AVG(r.attendance_pct), 2) AS category_avg_attendance
FROM STUDENT_RESULTS r
JOIN STUDENTS s ON r.student_id = s.student_id
GROUP BY s.dept_code, r.performance_category
ORDER BY s.dept_code, r.performance_category;

-- 11. IMPROVEMENT TRACKING & PERFORMANCE DECLINE (Current vs Previous Semester)
WITH sem_perf AS (
    SELECT
        r.student_id,
        s.name,
        s.dept_code,
        r.semester,
        ROUND(AVG(r.percentage), 2) AS curr_sem_pct,
        LAG(ROUND(AVG(r.percentage), 2)) OVER (PARTITION BY r.student_id ORDER BY r.semester) AS prev_sem_pct
    FROM STUDENT_RESULTS r
    JOIN STUDENTS s ON r.student_id = s.student_id
    WHERE r.percentage IS NOT NULL
    GROUP BY r.student_id, s.name, s.dept_code, r.semester
)
SELECT
    student_id,
    name,
    dept_code,
    semester,
    prev_sem_pct,
    curr_sem_pct,
    ROUND(curr_sem_pct - prev_sem_pct, 2) AS delta_pct,
    CASE
        WHEN (curr_sem_pct - prev_sem_pct) <= -FN_GET_THRESHOLD('DECLINE_ALERT_DROP_PCT', 10) THEN 'SIGNIFICANT_DECLINE'
        WHEN (curr_sem_pct - prev_sem_pct) < 0 THEN 'SLIGHT_DECLINE'
        WHEN (curr_sem_pct - prev_sem_pct) >= FN_GET_THRESHOLD('DECLINE_ALERT_DROP_PCT', 10) THEN 'STRONG_IMPROVEMENT'
        ELSE 'STABLE_OR_IMPROVING'
    END AS trajectory_status
FROM sem_perf
WHERE prev_sem_pct IS NOT NULL
ORDER BY delta_pct ASC;

-- 12. ATTENDANCE BAND VS AVERAGE MARKS (>90%, 75-90%, <75%)
WITH banded AS (
    SELECT
        r.student_id,
        r.subject_code,
        r.semester,
        r.percentage,
        r.attendance_pct,
        r.result_status,
        CASE
            WHEN r.attendance_pct > FN_GET_THRESHOLD('ATTENDANCE_HIGH_BAND_PCT', 90) THEN '>90% (High)'
            WHEN r.attendance_pct >= FN_GET_THRESHOLD('ATTENDANCE_MIN_PCT', 75) THEN '75-90% (Compliant)'
            ELSE '<75% (Shortage)'
        END AS attendance_band
    FROM STUDENT_RESULTS r
    JOIN ATTENDANCE a
      ON r.student_id = a.student_id
     AND r.subject_code = a.subject_code
     AND r.semester = a.semester
    WHERE a.classes_conducted > 0
      AND r.percentage IS NOT NULL
)
SELECT
    attendance_band,
    COUNT(*) AS total_records,
    ROUND(AVG(attendance_pct), 2) AS avg_attendance_pct,
    ROUND(AVG(percentage), 2) AS avg_marks_pct,
    ROUND(SUM(CASE WHEN result_status = 'PASS' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS pass_rate_pct
FROM banded
GROUP BY attendance_band
ORDER BY avg_attendance_pct DESC;

-- 13. CONFIGURABLE ALERT SUMMARY QUERY
SELECT
    alert_type,
    severity,
    COUNT(*) AS alert_count
FROM ALERTS
GROUP BY alert_type, severity
ORDER BY alert_count DESC;
