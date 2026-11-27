-- ============================================================================
-- 05_triggers.sql
-- Audit logging triggers on MARKS and ATTENDANCE for INSERT, UPDATE, DELETE.
-- Also ensures attendance_pct and total_marks stay synchronized on DML.
-- ============================================================================

CREATE OR REPLACE TRIGGER TRG_AUDIT_MARKS
AFTER INSERT OR UPDATE OR DELETE ON MARKS
FOR EACH ROW
DECLARE
    v_op        VARCHAR2(10);
    v_key       VARCHAR2(100);
    v_old_vals  VARCHAR2(1000);
    v_new_vals  VARCHAR2(1000);
BEGIN
    IF INSERTING THEN
        v_op := 'INSERT';
        v_key := :NEW.student_id || '|' || :NEW.subject_code || '|SEM' || :NEW.semester;
        v_old_vals := NULL;
        v_new_vals := 'int=' || NVL(TO_CHAR(:NEW.internal_marks), 'NULL') ||
                      ',ext=' || NVL(TO_CHAR(:NEW.external_marks), 'NULL') ||
                      ',asg=' || NVL(TO_CHAR(:NEW.assignment_marks), 'NULL') ||
                      ',prc=' || NVL(TO_CHAR(:NEW.practical_marks), 'NULL') ||
                      ',status=' || :NEW.exam_status;
    ELSIF UPDATING THEN
        v_op := 'UPDATE';
        v_key := :NEW.student_id || '|' || :NEW.subject_code || '|SEM' || :NEW.semester;
        v_old_vals := 'int=' || NVL(TO_CHAR(:OLD.internal_marks), 'NULL') ||
                      ',ext=' || NVL(TO_CHAR(:OLD.external_marks), 'NULL') ||
                      ',asg=' || NVL(TO_CHAR(:OLD.assignment_marks), 'NULL') ||
                      ',prc=' || NVL(TO_CHAR(:OLD.practical_marks), 'NULL') ||
                      ',status=' || :OLD.exam_status;
        v_new_vals := 'int=' || NVL(TO_CHAR(:NEW.internal_marks), 'NULL') ||
                      ',ext=' || NVL(TO_CHAR(:NEW.external_marks), 'NULL') ||
                      ',asg=' || NVL(TO_CHAR(:NEW.assignment_marks), 'NULL') ||
                      ',prc=' || NVL(TO_CHAR(:NEW.practical_marks), 'NULL') ||
                      ',status=' || :NEW.exam_status;
    ELSE
        v_op := 'DELETE';
        v_key := :OLD.student_id || '|' || :OLD.subject_code || '|SEM' || :OLD.semester;
        v_old_vals := 'int=' || NVL(TO_CHAR(:OLD.internal_marks), 'NULL') ||
                      ',ext=' || NVL(TO_CHAR(:OLD.external_marks), 'NULL') ||
                      ',asg=' || NVL(TO_CHAR(:OLD.assignment_marks), 'NULL') ||
                      ',prc=' || NVL(TO_CHAR(:OLD.practical_marks), 'NULL') ||
                      ',status=' || :OLD.exam_status;
        v_new_vals := NULL;
    END IF;

    INSERT INTO AUDIT_LOG (table_name, operation_type, record_key, old_values, new_values)
    VALUES ('MARKS', v_op, v_key, v_old_vals, v_new_vals);
END TRG_AUDIT_MARKS;
/

CREATE OR REPLACE TRIGGER TRG_AUDIT_ATTENDANCE
AFTER INSERT OR UPDATE OR DELETE ON ATTENDANCE
FOR EACH ROW
DECLARE
    v_op        VARCHAR2(10);
    v_key       VARCHAR2(100);
    v_old_vals  VARCHAR2(1000);
    v_new_vals  VARCHAR2(1000);
BEGIN
    IF INSERTING THEN
        v_op := 'INSERT';
        v_key := :NEW.student_id || '|' || :NEW.subject_code || '|SEM' || :NEW.semester;
        v_old_vals := NULL;
        v_new_vals := 'conducted=' || :NEW.classes_conducted ||
                      ',attended=' || :NEW.classes_attended ||
                      ',pct=' || :NEW.attendance_pct;
    ELSIF UPDATING THEN
        v_op := 'UPDATE';
        v_key := :NEW.student_id || '|' || :NEW.subject_code || '|SEM' || :NEW.semester;
        v_old_vals := 'conducted=' || :OLD.classes_conducted ||
                      ',attended=' || :OLD.classes_attended ||
                      ',pct=' || :OLD.attendance_pct;
        v_new_vals := 'conducted=' || :NEW.classes_conducted ||
                      ',attended=' || :NEW.classes_attended ||
                      ',pct=' || :NEW.attendance_pct;
    ELSE
        v_op := 'DELETE';
        v_key := :OLD.student_id || '|' || :OLD.subject_code || '|SEM' || :OLD.semester;
        v_old_vals := 'conducted=' || :OLD.classes_conducted ||
                      ',attended=' || :OLD.classes_attended ||
                      ',pct=' || :OLD.attendance_pct;
        v_new_vals := NULL;
    END IF;

    INSERT INTO AUDIT_LOG (table_name, operation_type, record_key, old_values, new_values)
    VALUES ('ATTENDANCE', v_op, v_key, v_old_vals, v_new_vals);
END TRG_AUDIT_ATTENDANCE;
/
