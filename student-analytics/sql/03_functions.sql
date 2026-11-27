-- ============================================================================
-- 03_functions.sql
-- PL/SQL Functions for safe attendance calculation, configurable threshold
-- lookups, dynamic GRADE_SCALE mapping, and performance categorization.
-- ============================================================================

-- 1. Safe Threshold Lookup from CONFIG_THRESHOLDS
CREATE OR REPLACE FUNCTION FN_GET_THRESHOLD (
    p_threshold_key IN VARCHAR2,
    p_default_val   IN NUMBER DEFAULT NULL
) RETURN NUMBER IS
    v_value CONFIG_THRESHOLDS.threshold_value%TYPE;
BEGIN
    SELECT threshold_value
      INTO v_value
      FROM CONFIG_THRESHOLDS
     WHERE threshold_key = UPPER(TRIM(p_threshold_key));

    RETURN v_value;
EXCEPTION
    WHEN NO_DATA_FOUND THEN
        RETURN p_default_val;
END FN_GET_THRESHOLD;
/

-- 2. Safe Attendance Percentage (zero-class & NULL safe; no ZERO_DIVIDE)
CREATE OR REPLACE FUNCTION FN_ATTENDANCE_PCT (
    p_classes_attended  IN NUMBER,
    p_classes_conducted IN NUMBER
) RETURN NUMBER IS
BEGIN
    IF p_classes_conducted IS NULL OR p_classes_conducted <= 0 THEN
        RETURN 0;
    END IF;
    IF p_classes_attended IS NULL OR p_classes_attended < 0 THEN
        RETURN 0;
    END IF;
    RETURN ROUND((p_classes_attended / p_classes_conducted) * 100, 2);
EXCEPTION
    WHEN ZERO_DIVIDE THEN
        RETURN 0;
END FN_ATTENDANCE_PCT;
/

-- 3. Dynamic Grade Calculation via GRADE_SCALE & CONFIG_THRESHOLDS
CREATE OR REPLACE FUNCTION FN_GET_GRADE (
    p_percentage        IN NUMBER,
    p_exam_status       IN VARCHAR2 DEFAULT 'Present',
    p_is_missing_marks  IN CHAR     DEFAULT 'N'
) RETURN VARCHAR2 IS
    v_grade_code    GRADE_SCALE.grade_code%TYPE;
    v_pass_mark_pct NUMBER;
BEGIN
    IF UPPER(TRIM(NVL(p_exam_status, 'Present'))) = 'ABSENT' THEN
        RETURN 'AB';
    END IF;

    IF UPPER(NVL(p_is_missing_marks, 'N')) = 'Y' OR p_percentage IS NULL THEN
        RETURN 'INC';
    END IF;

    v_pass_mark_pct := FN_GET_THRESHOLD('PASS_MARK_PCT', 40);

    IF ROUND(p_percentage, 2) < v_pass_mark_pct THEN
        RETURN 'F';
    END IF;

    SELECT grade_code
      INTO v_grade_code
      FROM (
          SELECT grade_code
            FROM GRADE_SCALE
           WHERE is_active = 'Y'
             AND ROUND(p_percentage, 2) >= min_pct
             AND ROUND(p_percentage, 2) <= max_pct
           ORDER BY min_pct DESC
      )
     WHERE ROWNUM = 1;

    RETURN v_grade_code;
EXCEPTION
    WHEN NO_DATA_FOUND THEN
        -- Fallback if percentage falls in a fractional boundary gap
        SELECT grade_code
          INTO v_grade_code
          FROM (
              SELECT grade_code
                FROM GRADE_SCALE
               WHERE is_active = 'Y'
                 AND ROUND(p_percentage, 2) >= min_pct
               ORDER BY min_pct DESC
          )
         WHERE ROWNUM = 1;
        RETURN v_grade_code;
END FN_GET_GRADE;
/

-- 4. Grade Points Lookup
CREATE OR REPLACE FUNCTION FN_GET_GRADE_POINTS (
    p_grade_code IN VARCHAR2
) RETURN NUMBER IS
    v_gp GRADE_SCALE.grade_points%TYPE;
BEGIN
    IF p_grade_code IN ('AB', 'INC', 'F') THEN
        RETURN 0;
    END IF;

    SELECT grade_points
      INTO v_gp
      FROM GRADE_SCALE
     WHERE grade_code = p_grade_code
       AND is_active = 'Y';

    RETURN v_gp;
EXCEPTION
    WHEN NO_DATA_FOUND THEN
        RETURN 0;
END FN_GET_GRADE_POINTS;
/

-- 5. Performance Categorization (Excellent / Good / Average / Poor)
CREATE OR REPLACE FUNCTION FN_PERF_CATEGORY (
    p_percentage IN NUMBER
) RETURN VARCHAR2 IS
    v_exc_min   NUMBER := FN_GET_THRESHOLD('PERF_EXCELLENT_MIN', 85);
    v_good_min  NUMBER := FN_GET_THRESHOLD('PERF_GOOD_MIN', 70);
    v_avg_min   NUMBER := FN_GET_THRESHOLD('PERF_AVERAGE_MIN', 50);
BEGIN
    IF p_percentage IS NULL THEN
        RETURN 'Poor';
    ELSIF p_percentage >= v_exc_min THEN
        RETURN 'Excellent';
    ELSIF p_percentage >= v_good_min THEN
        RETURN 'Good';
    ELSIF p_percentage >= v_avg_min THEN
        RETURN 'Average';
    ELSE
        RETURN 'Poor';
    END IF;
END FN_PERF_CATEGORY;
/
