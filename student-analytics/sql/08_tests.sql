-- ============================================================================
-- 08_tests.sql
-- Automated Oracle PL/SQL Verification Suite
-- Verifies constraints, functions, stored procedures, triggers, and analytic rules.
-- Prints a PASS/FAIL summary table via DBMS_OUTPUT.
-- ============================================================================

SET SERVEROUTPUT ON SIZE UNLIMITED;

DECLARE
    v_pass_count NUMBER := 0;
    v_fail_count NUMBER := 0;
    v_att_pct    NUMBER;
    v_grade      VARCHAR2(10);
    v_cnt        NUMBER;
    v_rank_1     NUMBER;
    v_rank_2     NUMBER;

    PROCEDURE assert_test(p_name VARCHAR2, p_cond BOOLEAN, p_detail VARCHAR2 DEFAULT '') IS
    BEGIN
        IF p_cond THEN
            v_pass_count := v_pass_count + 1;
            DBMS_OUTPUT.PUT_LINE(RPAD(p_name, 48) || ' | PASS | ' || p_detail);
        ELSE
            v_fail_count := v_fail_count + 1;
            DBMS_OUTPUT.PUT_LINE(RPAD(p_name, 48) || ' | FAIL | ' || p_detail);
        END IF;
    END;
BEGIN
    DBMS_OUTPUT.PUT_LINE('========================================================================================');
    DBMS_OUTPUT.PUT_LINE('ORACLE PL/SQL VERIFICATION TEST SUITE - STUDENT ANALYTICS SYSTEM');
    DBMS_OUTPUT.PUT_LINE('========================================================================================');

    -- Test 1: Zero classes conducted -> No division by zero
    v_att_pct := FN_ATTENDANCE_PCT(0, 0);
    assert_test('T01: Zero classes (no ZERO_DIVIDE)', v_att_pct = 0, 'FN_ATTENDANCE_PCT(0,0) = ' || v_att_pct);

    -- Test 2: Exactly 75% attendance -> NOT flagged in shortage view logic
    v_att_pct := FN_ATTENDANCE_PCT(30, 40);
    assert_test('T02: Exact 75% attendance NOT flagged',
                v_att_pct = 75 AND NOT (v_att_pct < FN_GET_THRESHOLD('ATTENDANCE_MIN_PCT', 75)),
                '30/40 = ' || v_att_pct || '%');

    -- Test 3: Attendance < 75% -> flagged
    v_att_pct := FN_ATTENDANCE_PCT(29, 40);
    assert_test('T03: Attendance < 75% IS flagged',
                v_att_pct < FN_GET_THRESHOLD('ATTENDANCE_MIN_PCT', 75),
                '29/40 = ' || v_att_pct || '%');

    -- Test 4: Missing marks -> INC grade
    v_grade := FN_GET_GRADE(NULL, 'Present', 'Y');
    assert_test('T04: Missing marks -> INC', v_grade = 'INC', 'Returned grade = ' || v_grade);

    -- Test 5: Absent student -> AB grade
    v_grade := FN_GET_GRADE(0, 'Absent', 'N');
    assert_test('T05: Absent student -> AB', v_grade = 'AB', 'Returned grade = ' || v_grade);

    -- Test 6: Failed student (< pass mark 40%) -> F grade
    v_grade := FN_GET_GRADE(39, 'Present', 'N');
    assert_test('T06: Below pass mark -> F', v_grade = 'F', '39% -> ' || v_grade);

    -- Test 7: Boundary grades (40% -> C, 90% -> O)
    assert_test('T07: Exact 40% -> C, Exact 90% -> O',
                FN_GET_GRADE(40, 'Present', 'N') = 'C' AND FN_GET_GRADE(90, 'Present', 'N') = 'O',
                '40%=' || FN_GET_GRADE(40, 'Present', 'N') || ', 90%=' || FN_GET_GRADE(90, 'Present', 'N'));

    -- Test 8: Constraint - Attendance > 100% rejected by CHK_ATT_LE_CONDUCTED
    DECLARE
        v_blocked BOOLEAN := FALSE;
    BEGIN
        SAVEPOINT sp_t8;
        INSERT INTO ATTENDANCE (student_id, subject_code, semester, classes_conducted, classes_attended, attendance_pct)
        SELECT student_id, subject_code, 8, 20, 25, 100
          FROM STUDENT_RESULTS WHERE ROWNUM = 1;
        ROLLBACK TO sp_t8;
    EXCEPTION
        WHEN OTHERS THEN
            v_blocked := TRUE;
            ROLLBACK TO sp_t8;
    END;
    -- Note: evaluate constraint test via dynamic SQL inside a sub-block
    DECLARE
        v_blocked BOOLEAN := FALSE;
    BEGIN
        SAVEPOINT sp_t8b;
        INSERT INTO ATTENDANCE (student_id, subject_code, semester, classes_conducted, classes_attended, attendance_pct)
        SELECT student_id, subject_code, 8, 20, 25, 100
          FROM STUDENT_RESULTS WHERE ROWNUM = 1;
        ROLLBACK TO sp_t8b;
        assert_test('T08: Attendance > 100% rejected', FALSE, 'Constraint did not fire');
    EXCEPTION
        WHEN OTHERS THEN
            ROLLBACK TO sp_t8b;
            assert_test('T08: Attendance > 100% rejected', TRUE, 'Rejected with: ' || SQLERRM);
    END;

    -- Test 9: Constraint - Marks > max_total_marks rejected by CHK_MARKS_LE_MAX
    BEGIN
        SAVEPOINT sp_t9;
        INSERT INTO MARKS (student_id, subject_code, semester, internal_marks, external_marks, assignment_marks, practical_marks, max_total_marks, exam_status)
        SELECT s.student_id, sub.subject_code, 8, 50, 80, 20, 30, 100, 'Present'
          FROM STUDENTS s, SUBJECTS sub
         WHERE ROWNUM = 1;
        ROLLBACK TO sp_t9;
        assert_test('T09: Marks > max_total rejected', FALSE, 'Constraint did not fire');
    EXCEPTION
        WHEN OTHERS THEN
            ROLLBACK TO sp_t9;
            assert_test('T09: Marks > max_total rejected', TRUE, 'Rejected with: ' || SQLERRM);
    END;

    -- Test 10: Duplicate student_id rejected by PK_STUDENTS
    BEGIN
        SAVEPOINT sp_t10;
        INSERT INTO STUDENTS (student_id, name, dept_code, current_semester, class_name, section_code, email)
        SELECT student_id, name, dept_code, current_semester, class_name, section_code, 'dup_' || email
          FROM STUDENTS WHERE ROWNUM = 1;
        ROLLBACK TO sp_t10;
        assert_test('T10: Duplicate student_id rejected', FALSE, 'PK did not fire');
    EXCEPTION
        WHEN DUP_VAL_ON_INDEX THEN
            ROLLBACK TO sp_t10;
            assert_test('T10: Duplicate student_id rejected', TRUE, 'Rejected by PK_STUDENTS (DUP_VAL_ON_INDEX)');
    END;

    -- Test 11: Equal marks receive equal DENSE_RANK (MAN017 & MAN018)
    SELECT COUNT(DISTINCT subject_rank), MIN(subject_rank)
      INTO v_cnt, v_rank_1
      FROM VW_STUDENT_RESULTS
     WHERE student_id IN ('MAN017', 'MAN018');
    assert_test('T11: Equal marks receive equal rank', v_cnt = 1 AND v_rank_1 IS NOT NULL,
                'Distinct ranks for MAN017/MAN018 = ' || v_cnt);

    -- Test 12: Audit trigger logged records in AUDIT_LOG
    SELECT COUNT(*) INTO v_cnt FROM AUDIT_LOG WHERE table_name IN ('MARKS', 'ATTENDANCE');
    assert_test('T12: Audit triggers populated AUDIT_LOG', v_cnt > 0, 'AUDIT_LOG rows = ' || v_cnt);

    DBMS_OUTPUT.PUT_LINE('========================================================================================');
    DBMS_OUTPUT.PUT_LINE('SUMMARY: PASSED = ' || v_pass_count || ' | FAILED = ' || v_fail_count);
    DBMS_OUTPUT.PUT_LINE('========================================================================================');
END;
/
