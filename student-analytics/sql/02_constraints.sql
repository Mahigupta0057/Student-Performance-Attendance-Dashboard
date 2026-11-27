-- ============================================================================
-- 02_constraints.sql
-- Enforces Primary Keys, Foreign Keys, UNIQUE, NOT NULL, CHECK constraints,
-- and performance indexes on the Student Academic Performance schema.
-- ============================================================================

-- Primary Keys
ALTER TABLE DEPARTMENTS        ADD CONSTRAINT PK_DEPARTMENTS        PRIMARY KEY (dept_code);
ALTER TABLE CONFIG_THRESHOLDS  ADD CONSTRAINT PK_CONFIG_THRESHOLDS  PRIMARY KEY (threshold_key);
ALTER TABLE GRADE_SCALE        ADD CONSTRAINT PK_GRADE_SCALE        PRIMARY KEY (grade_id);
ALTER TABLE STUDENTS           ADD CONSTRAINT PK_STUDENTS           PRIMARY KEY (student_id);
ALTER TABLE SUBJECTS           ADD CONSTRAINT PK_SUBJECTS           PRIMARY KEY (subject_code);
ALTER TABLE MARKS              ADD CONSTRAINT PK_MARKS              PRIMARY KEY (mark_id);
ALTER TABLE ATTENDANCE         ADD CONSTRAINT PK_ATTENDANCE         PRIMARY KEY (attendance_id);
ALTER TABLE STUDENT_RESULTS    ADD CONSTRAINT PK_STUDENT_RESULTS    PRIMARY KEY (result_id);
ALTER TABLE AUDIT_LOG          ADD CONSTRAINT PK_AUDIT_LOG          PRIMARY KEY (audit_id);
ALTER TABLE ALERTS             ADD CONSTRAINT PK_ALERTS             PRIMARY KEY (alert_id);

-- Unique Constraints
ALTER TABLE GRADE_SCALE        ADD CONSTRAINT UQ_GRADE_SCALE_CODE   UNIQUE (grade_code);
ALTER TABLE STUDENTS           ADD CONSTRAINT UQ_STUDENTS_EMAIL     UNIQUE (email);
ALTER TABLE MARKS              ADD CONSTRAINT UQ_MARKS_STU_SUB_SEM  UNIQUE (student_id, subject_code, semester);
ALTER TABLE ATTENDANCE         ADD CONSTRAINT UQ_ATT_STU_SUB_SEM    UNIQUE (student_id, subject_code, semester);
ALTER TABLE STUDENT_RESULTS    ADD CONSTRAINT UQ_RES_STU_SUB_SEM    UNIQUE (student_id, subject_code, semester);

-- Foreign Keys
ALTER TABLE STUDENTS
    ADD CONSTRAINT FK_STUDENTS_DEPT FOREIGN KEY (dept_code) REFERENCES DEPARTMENTS (dept_code);

ALTER TABLE SUBJECTS
    ADD CONSTRAINT FK_SUBJECTS_DEPT FOREIGN KEY (dept_code) REFERENCES DEPARTMENTS (dept_code);

ALTER TABLE MARKS
    ADD CONSTRAINT FK_MARKS_STUDENT FOREIGN KEY (student_id) REFERENCES STUDENTS (student_id);
ALTER TABLE MARKS
    ADD CONSTRAINT FK_MARKS_SUBJECT FOREIGN KEY (subject_code) REFERENCES SUBJECTS (subject_code);

ALTER TABLE ATTENDANCE
    ADD CONSTRAINT FK_ATT_STUDENT FOREIGN KEY (student_id) REFERENCES STUDENTS (student_id);
ALTER TABLE ATTENDANCE
    ADD CONSTRAINT FK_ATT_SUBJECT FOREIGN KEY (subject_code) REFERENCES SUBJECTS (subject_code);

ALTER TABLE STUDENT_RESULTS
    ADD CONSTRAINT FK_RES_STUDENT FOREIGN KEY (student_id) REFERENCES STUDENTS (student_id);
ALTER TABLE STUDENT_RESULTS
    ADD CONSTRAINT FK_RES_SUBJECT FOREIGN KEY (subject_code) REFERENCES SUBJECTS (subject_code);

ALTER TABLE ALERTS
    ADD CONSTRAINT FK_ALERTS_STUDENT FOREIGN KEY (student_id) REFERENCES STUDENTS (student_id);
ALTER TABLE ALERTS
    ADD CONSTRAINT FK_ALERTS_SUBJECT FOREIGN KEY (subject_code) REFERENCES SUBJECTS (subject_code);

-- CHECK Constraints
ALTER TABLE GRADE_SCALE
    ADD CONSTRAINT CHK_GRADE_RANGE CHECK (min_pct >= 0 AND max_pct <= 100 AND min_pct <= max_pct);
ALTER TABLE GRADE_SCALE
    ADD CONSTRAINT CHK_GRADE_FLAGS CHECK (is_passing IN ('Y', 'N') AND is_active IN ('Y', 'N'));

ALTER TABLE STUDENTS
    ADD CONSTRAINT CHK_STU_SEM CHECK (current_semester BETWEEN 1 AND 8);

ALTER TABLE SUBJECTS
    ADD CONSTRAINT CHK_SUB_SEM CHECK (semester BETWEEN 1 AND 8);
ALTER TABLE SUBJECTS
    ADD CONSTRAINT CHK_SUB_MAX CHECK (
        max_internal >= 0 AND max_external >= 0 AND max_assignment >= 0
        AND max_practical >= 0 AND max_total_marks > 0
    );

-- Marks domain checks: non-negative and total <= max_total_marks
ALTER TABLE MARKS
    ADD CONSTRAINT CHK_MARKS_NONNEG CHECK (
        (internal_marks IS NULL OR internal_marks >= 0) AND
        (external_marks IS NULL OR external_marks >= 0) AND
        (assignment_marks IS NULL OR assignment_marks >= 0) AND
        (practical_marks IS NULL OR practical_marks >= 0)
    );
ALTER TABLE MARKS
    ADD CONSTRAINT CHK_MARKS_LE_MAX CHECK (
        NVL(internal_marks, 0) + NVL(external_marks, 0) +
        NVL(assignment_marks, 0) + NVL(practical_marks, 0) <= max_total_marks
    );
ALTER TABLE MARKS
    ADD CONSTRAINT CHK_MARKS_STATUS CHECK (exam_status IN ('Present', 'Absent'));
ALTER TABLE MARKS
    ADD CONSTRAINT CHK_MARKS_MISSING_FLAG CHECK (is_missing_marks IN ('Y', 'N'));

-- Attendance domain checks: >= 0 and attended <= conducted
ALTER TABLE ATTENDANCE
    ADD CONSTRAINT CHK_ATT_CONDUCTED_NONNEG CHECK (classes_conducted >= 0);
ALTER TABLE ATTENDANCE
    ADD CONSTRAINT CHK_ATT_ATTENDED_NONNEG CHECK (classes_attended >= 0);
ALTER TABLE ATTENDANCE
    ADD CONSTRAINT CHK_ATT_LE_CONDUCTED CHECK (classes_attended <= classes_conducted);
ALTER TABLE ATTENDANCE
    ADD CONSTRAINT CHK_ATT_PCT_RANGE CHECK (attendance_pct BETWEEN 0 AND 100);

ALTER TABLE ALERTS
    ADD CONSTRAINT CHK_ALERTS_SEV CHECK (severity IN ('INFO', 'WARNING', 'HIGH', 'CRITICAL'));
ALTER TABLE ALERTS
    ADD CONSTRAINT CHK_ALERTS_RES CHECK (is_resolved IN ('Y', 'N'));

-- Analytical Indexes
CREATE INDEX IDX_STUDENTS_DEPT_CLASS ON STUDENTS (dept_code, section_code);
CREATE INDEX IDX_MARKS_SEM_SUB ON MARKS (semester, subject_code);
CREATE INDEX IDX_ATT_SEM_PCT ON ATTENDANCE (semester, attendance_pct);
CREATE INDEX IDX_RES_SEM_GRADE ON STUDENT_RESULTS (semester, grade_code, result_status);
CREATE INDEX IDX_ALERTS_TYPE_SEV ON ALERTS (alert_type, severity, semester);
CREATE INDEX IDX_AUDIT_TABLE_TIME ON AUDIT_LOG (table_name, changed_at);
