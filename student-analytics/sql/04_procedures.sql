-- ============================================================================
-- 04_procedures.sql
-- Stored Procedures for:
--   1. Transactional data loading (SAVEPOINT / COMMIT / ROLLBACK / logging)
--   2. Automatic grade calculation & result generation via GRADE_SCALE
--   3. Configurable threshold-driven alerts generation
-- ============================================================================

-- 1. Transactional Loader Procedure for Marks & Attendance
CREATE OR REPLACE PROCEDURE SP_UPSERT_MARK_AND_ATTENDANCE (
    p_student_id        IN VARCHAR2,
    p_subject_code      IN VARCHAR2,
    p_semester          IN NUMBER,
    p_internal_marks    IN NUMBER,
    p_external_marks    IN NUMBER,
    p_assignment_marks  IN NUMBER,
    p_practical_marks   IN NUMBER,
    p_max_total_marks   IN NUMBER,
    p_exam_status       IN VARCHAR2,
    p_classes_conducted IN NUMBER,
    p_classes_attended  IN NUMBER
) IS
    v_is_missing CHAR(1) := 'N';
    v_total      NUMBER(7, 2) := NULL;
    v_pct        NUMBER(6, 2) := NULL;
    v_att_pct    NUMBER(6, 2) := 0;
    v_err_msg    VARCHAR2(4000);
BEGIN
    SAVEPOINT sp_before_upsert;

    IF p_internal_marks IS NULL OR p_external_marks IS NULL
       OR p_assignment_marks IS NULL OR p_practical_marks IS NULL THEN
        v_is_missing := 'Y';
    END IF;

    IF UPPER(TRIM(NVL(p_exam_status, 'Present'))) = 'PRESENT' AND v_is_missing = 'N' THEN
        v_total := ROUND(p_internal_marks + p_external_marks + p_assignment_marks + p_practical_marks, 2);
        IF p_max_total_marks > 0 THEN
            v_pct := ROUND((v_total / p_max_total_marks) * 100, 2);
        END IF;
    END IF;

    v_att_pct := FN_ATTENDANCE_PCT(p_classes_attended, p_classes_conducted);

    MERGE INTO MARKS m
    USING (SELECT p_student_id AS sid, p_subject_code AS sub, p_semester AS sem FROM DUAL) src
       ON (m.student_id = src.sid AND m.subject_code = src.sub AND m.semester = src.sem)
    WHEN MATCHED THEN
        UPDATE SET
            m.internal_marks   = p_internal_marks,
            m.external_marks   = p_external_marks,
            m.assignment_marks = p_assignment_marks,
            m.practical_marks  = p_practical_marks,
            m.max_total_marks  = p_max_total_marks,
            m.exam_status      = p_exam_status,
            m.is_missing_marks = v_is_missing,
            m.total_marks      = v_total,
            m.percentage       = v_pct,
            m.updated_at       = SYSTIMESTAMP
    WHEN NOT MATCHED THEN
        INSERT (
            student_id, subject_code, semester,
            internal_marks, external_marks, assignment_marks, practical_marks,
            max_total_marks, exam_status, is_missing_marks, total_marks, percentage
        ) VALUES (
            p_student_id, p_subject_code, p_semester,
            p_internal_marks, p_external_marks, p_assignment_marks, p_practical_marks,
            p_max_total_marks, p_exam_status, v_is_missing, v_total, v_pct
        );

    MERGE INTO ATTENDANCE a
    USING (SELECT p_student_id AS sid, p_subject_code AS sub, p_semester AS sem FROM DUAL) src
       ON (a.student_id = src.sid AND a.subject_code = src.sub AND a.semester = src.sem)
    WHEN MATCHED THEN
        UPDATE SET
            a.classes_conducted = p_classes_conducted,
            a.classes_attended  = p_classes_attended,
            a.attendance_pct    = v_att_pct,
            a.updated_at        = SYSTIMESTAMP
    WHEN NOT MATCHED THEN
        INSERT (
            student_id, subject_code, semester,
            classes_conducted, classes_attended, attendance_pct
        ) VALUES (
            p_student_id, p_subject_code, p_semester,
            p_classes_conducted, p_classes_attended, v_att_pct
        );

    COMMIT;
EXCEPTION
    WHEN OTHERS THEN
        v_err_msg := SQLERRM;
        ROLLBACK TO sp_before_upsert;
        INSERT INTO AUDIT_LOG (table_name, operation_type, record_key, old_values, new_values)
        VALUES (
            'SP_UPSERT_MARK_AND_ATTENDANCE',
            'ERROR',
            p_student_id || '|' || p_subject_code || '|' || p_semester,
            NULL,
            v_err_msg
        );
        COMMIT;
        RAISE;
END SP_UPSERT_MARK_AND_ATTENDANCE;
/

-- 2. Automatic Grade & Result Calculation Stored Procedure
CREATE OR REPLACE PROCEDURE SP_CALCULATE_RESULTS (
    p_semester IN NUMBER DEFAULT NULL
) IS
    v_pass_mark_pct NUMBER := FN_GET_THRESHOLD('PASS_MARK_PCT', 40);
    v_err_msg       VARCHAR2(4000);
BEGIN
    SAVEPOINT sp_before_calc;

    MERGE INTO STUDENT_RESULTS r
    USING (
        SELECT
            m.student_id,
            m.subject_code,
            m.semester,
            CASE
                WHEN UPPER(m.exam_status) = 'ABSENT' OR m.is_missing_marks = 'Y' THEN NULL
                ELSE ROUND(NVL(m.internal_marks,0) + NVL(m.external_marks,0)
                           + NVL(m.assignment_marks,0) + NVL(m.practical_marks,0), 2)
            END AS calc_total_marks,
            m.max_total_marks,
            CASE
                WHEN UPPER(m.exam_status) = 'ABSENT' OR m.is_missing_marks = 'Y' OR m.max_total_marks <= 0 THEN NULL
                ELSE ROUND(((NVL(m.internal_marks,0) + NVL(m.external_marks,0)
                             + NVL(m.assignment_marks,0) + NVL(m.practical_marks,0)) / m.max_total_marks) * 100, 2)
            END AS calc_pct,
            m.exam_status,
            m.is_missing_marks,
            NVL(FN_ATTENDANCE_PCT(a.classes_attended, a.classes_conducted), 0) AS calc_att_pct
        FROM MARKS m
        LEFT JOIN ATTENDANCE a
          ON m.student_id = a.student_id
         AND m.subject_code = a.subject_code
         AND m.semester = a.semester
        WHERE p_semester IS NULL OR m.semester = p_semester
    ) src
    ON (r.student_id = src.student_id AND r.subject_code = src.subject_code AND r.semester = src.semester)
    WHEN MATCHED THEN
        UPDATE SET
            r.total_marks          = src.calc_total_marks,
            r.max_total_marks      = src.max_total_marks,
            r.percentage           = src.calc_pct,
            r.grade_code           = FN_GET_GRADE(src.calc_pct, src.exam_status, src.is_missing_marks),
            r.grade_points         = FN_GET_GRADE_POINTS(FN_GET_GRADE(src.calc_pct, src.exam_status, src.is_missing_marks)),
            r.result_status        = CASE
                                         WHEN UPPER(src.exam_status) = 'ABSENT' THEN 'ABSENT'
                                         WHEN src.is_missing_marks = 'Y' OR src.calc_pct IS NULL THEN 'MISSING_MARKS'
                                         WHEN src.calc_pct < v_pass_mark_pct THEN 'FAIL'
                                         ELSE 'PASS'
                                     END,
            r.attendance_pct       = src.calc_att_pct,
            r.performance_category = FN_PERF_CATEGORY(src.calc_pct),
            r.calculated_at        = SYSTIMESTAMP
    WHEN NOT MATCHED THEN
        INSERT (
            student_id, subject_code, semester, total_marks, max_total_marks,
            percentage, grade_code, grade_points, result_status,
            attendance_pct, performance_category
        ) VALUES (
            src.student_id,
            src.subject_code,
            src.semester,
            src.calc_total_marks,
            src.max_total_marks,
            src.calc_pct,
            FN_GET_GRADE(src.calc_pct, src.exam_status, src.is_missing_marks),
            FN_GET_GRADE_POINTS(FN_GET_GRADE(src.calc_pct, src.exam_status, src.is_missing_marks)),
            CASE
                WHEN UPPER(src.exam_status) = 'ABSENT' THEN 'ABSENT'
                WHEN src.is_missing_marks = 'Y' OR src.calc_pct IS NULL THEN 'MISSING_MARKS'
                WHEN src.calc_pct < v_pass_mark_pct THEN 'FAIL'
                ELSE 'PASS'
            END,
            src.calc_att_pct,
            FN_PERF_CATEGORY(src.calc_pct)
        );

    COMMIT;
EXCEPTION
    WHEN OTHERS THEN
        v_err_msg := SQLERRM;
        ROLLBACK TO sp_before_calc;
        INSERT INTO AUDIT_LOG (table_name, operation_type, record_key, new_values)
        VALUES ('SP_CALCULATE_RESULTS', 'ERROR', NVL(TO_CHAR(p_semester), 'ALL'), v_err_msg);
        COMMIT;
        RAISE;
END SP_CALCULATE_RESULTS;
/

-- 3. Configurable Alert Generation Procedure
CREATE OR REPLACE PROCEDURE SP_GENERATE_ALERTS (
    p_semester IN NUMBER DEFAULT NULL
) IS
    v_att_min       NUMBER := FN_GET_THRESHOLD('ATTENDANCE_MIN_PCT', 75);
    v_att_crit      NUMBER := FN_GET_THRESHOLD('ATTENDANCE_CRITICAL_PCT', 60);
    v_pass_mark     NUMBER := FN_GET_THRESHOLD('PASS_MARK_PCT', 40);
    v_excellent     NUMBER := FN_GET_THRESHOLD('EXCELLENT_PCT', 90);
    v_decline_drop  NUMBER := FN_GET_THRESHOLD('DECLINE_ALERT_DROP_PCT', 10);
    v_err_msg       VARCHAR2(4000);
BEGIN
    SAVEPOINT sp_before_alerts;

    IF p_semester IS NULL THEN
        DELETE FROM ALERTS;
    ELSE
        DELETE FROM ALERTS WHERE semester = p_semester;
    END IF;

    -- A. Critical Attendance (< 60%)
    INSERT INTO ALERTS (student_id, subject_code, semester, alert_type, severity, metric_value, threshold_value, alert_message)
    SELECT a.student_id, a.subject_code, a.semester,
           'CRITICAL_ATTENDANCE', 'CRITICAL', a.attendance_pct, v_att_crit,
           'Critical attendance ' || a.attendance_pct || '% (< ' || v_att_crit || '%)'
      FROM ATTENDANCE a
     WHERE a.classes_conducted > 0
       AND a.attendance_pct < v_att_crit
       AND (p_semester IS NULL OR a.semester = p_semester);

    -- B. Low Attendance (60% <= att < 75%; exactly 75% is NOT flagged)
    INSERT INTO ALERTS (student_id, subject_code, semester, alert_type, severity, metric_value, threshold_value, alert_message)
    SELECT a.student_id, a.subject_code, a.semester,
           'LOW_ATTENDANCE', 'WARNING', a.attendance_pct, v_att_min,
           'Low attendance ' || a.attendance_pct || '% (< ' || v_att_min || '%)'
      FROM ATTENDANCE a
     WHERE a.classes_conducted > 0
       AND a.attendance_pct >= v_att_crit
       AND a.attendance_pct < v_att_min
       AND (p_semester IS NULL OR a.semester = p_semester);

    -- C. Academic Warning (Below pass mark)
    INSERT INTO ALERTS (student_id, subject_code, semester, alert_type, severity, metric_value, threshold_value, alert_message)
    SELECT r.student_id, r.subject_code, r.semester,
           'ACADEMIC_WARNING', 'HIGH', r.percentage, v_pass_mark,
           'Failed subject with ' || r.percentage || '% (< ' || v_pass_mark || '%)'
      FROM STUDENT_RESULTS r
     WHERE r.result_status = 'FAIL'
       AND (p_semester IS NULL OR r.semester = p_semester);

    -- D. Excellent Performance (> 90%)
    INSERT INTO ALERTS (student_id, subject_code, semester, alert_type, severity, metric_value, threshold_value, alert_message)
    SELECT r.student_id, r.subject_code, r.semester,
           'EXCELLENT_PERFORMANCE', 'INFO', r.percentage, v_excellent,
           'Excellent score ' || r.percentage || '% (> ' || v_excellent || '%)'
      FROM STUDENT_RESULTS r
     WHERE r.result_status = 'PASS'
       AND r.percentage > v_excellent
       AND (p_semester IS NULL OR r.semester = p_semester);

    -- E. Missing Marks
    INSERT INTO ALERTS (student_id, subject_code, semester, alert_type, severity, metric_value, threshold_value, alert_message)
    SELECT r.student_id, r.subject_code, r.semester,
           'MISSING_MARKS', 'WARNING', NULL, NULL,
           'Missing one or more mark components while exam_status=Present'
      FROM STUDENT_RESULTS r
     WHERE r.result_status = 'MISSING_MARKS'
       AND (p_semester IS NULL OR r.semester = p_semester);

    -- F. Absent in Exam
    INSERT INTO ALERTS (student_id, subject_code, semester, alert_type, severity, metric_value, threshold_value, alert_message)
    SELECT r.student_id, r.subject_code, r.semester,
           'ABSENT_IN_EXAM', 'WARNING', NULL, NULL,
           'Student marked Absent for subject examination'
      FROM STUDENT_RESULTS r
     WHERE r.result_status = 'ABSENT'
       AND (p_semester IS NULL OR r.semester = p_semester);

    -- G. Semester-over-Semester Performance Decline
    INSERT INTO ALERTS (student_id, subject_code, semester, alert_type, severity, metric_value, threshold_value, alert_message)
    SELECT student_id, NULL, semester,
           'PERFORMANCE_DECLINE', 'HIGH', ROUND(prev_avg - curr_avg, 2), v_decline_drop,
           'Semester average dropped by ' || ROUND(prev_avg - curr_avg, 2) || ' percentage points (from '
           || ROUND(prev_avg, 2) || '% to ' || ROUND(curr_avg, 2) || '%)'
      FROM (
          SELECT student_id,
                 semester,
                 AVG(percentage) AS curr_avg,
                 LAG(AVG(percentage)) OVER (PARTITION BY student_id ORDER BY semester) AS prev_avg
            FROM STUDENT_RESULTS
           WHERE percentage IS NOT NULL
           GROUP BY student_id, semester
      )
     WHERE prev_avg IS NOT NULL
       AND (prev_avg - curr_avg) >= v_decline_drop
       AND (p_semester IS NULL OR semester = p_semester);

    COMMIT;
EXCEPTION
    WHEN OTHERS THEN
        v_err_msg := SQLERRM;
        ROLLBACK TO sp_before_alerts;
        INSERT INTO AUDIT_LOG (table_name, operation_type, record_key, new_values)
        VALUES ('SP_GENERATE_ALERTS', 'ERROR', NVL(TO_CHAR(p_semester), 'ALL'), v_err_msg);
        COMMIT;
        RAISE;
END SP_GENERATE_ALERTS;
/
