"""
Phase 4: Comprehensive Pytest Suite for the Student Academic Performance Analytics System.

Covers every mandatory business rule, dirty-data check, ranking tie handling,
zero-division guard, manual verification (25 students), configurable thresholds,
Oracle dry-run preparation, and SQL script completeness.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alerts import generate_alerts
from analytics import compute_all_analytics
from clean_transform import clean_and_transform_records, clean_students
from config import (
    DATA_CLEANED_DIR,
    DATA_DIR,
    DATA_RAW_DIR,
    SQL_DIR,
    ThresholdConfig,
    compute_attendance_pct,
    map_grade,
)
from data_quality import inspect_records_quality, inspect_students_quality, verify_manual_students
from load_to_oracle import load_all_to_oracle


@pytest.fixture(scope="module")
def raw_datasets():
    students_raw = pd.read_csv(DATA_RAW_DIR / "students_raw.csv")
    subjects_df = pd.read_csv(DATA_RAW_DIR / "subjects_raw.csv")
    records_raw = pd.read_csv(DATA_RAW_DIR / "academic_records_raw.csv")
    return students_raw, subjects_df, records_raw


@pytest.fixture(scope="module")
def cleaned_results():
    return pd.read_csv(DATA_CLEANED_DIR / "student_results_cleaned.csv")


def test_missing_marks_status_and_absent_handling():
    """Missing marks while Present -> INC / MISSING_MARKS; Absent -> AB / ABSENT."""
    res_missing = map_grade(None, exam_status="Present", has_missing_marks=True)
    assert res_missing["grade"] == "INC"
    assert res_missing["result_status"] == "MISSING_MARKS"
    assert res_missing["is_pass"] is False

    res_absent = map_grade(0.0, exam_status="Absent", has_missing_marks=False)
    assert res_absent["grade"] == "AB"
    assert res_absent["result_status"] == "ABSENT"
    assert res_absent["is_pass"] is False


def test_duplicate_student_id_detected_and_cleaned(raw_datasets):
    """Duplicate student IDs and duplicate academic record keys are detected and removed."""
    students_raw, _, records_raw = raw_datasets
    stu_dq = inspect_students_quality(students_raw)
    rec_dq, _ = inspect_records_quality(records_raw)

    assert stu_dq["duplicate_student_id_rows"] >= 12
    assert rec_dq["duplicate_record_keys"] >= 25

    students_clean, stu_stats = clean_students(students_raw)
    assert stu_stats["students_dropped_dups"] >= 12
    assert students_clean["student_id"].is_unique


def test_attendance_threshold_below_75_flagged_and_exact_75_not_flagged(cleaned_results):
    """Attendance < 75% is flagged; attendance == 75.0% is NOT flagged."""
    exact_75 = cleaned_results[
        (cleaned_results["classes_conducted"] > 0)
        & (cleaned_results["attendance_pct"] == 75.0)
    ]
    assert len(exact_75) > 0
    assert (exact_75["is_low_attendance"] == False).all()  # noqa: E712

    below_75 = cleaned_results[
        (cleaned_results["classes_conducted"] > 0)
        & (cleaned_results["attendance_pct"] < 75.0)
    ]
    assert len(below_75) > 0
    assert (below_75["is_low_attendance"] == True).all()  # noqa: E712


def test_attendance_above_100_marked_invalid(raw_datasets):
    """Attendance > 100% (attended > conducted) is detected as invalid."""
    _, _, records_raw = raw_datasets
    summary, flagged = inspect_records_quality(records_raw)
    assert summary["attendance_above_100_rows"] >= 18

    over_att = flagged[flagged["dq_attendance_above_100"]]
    assert len(over_att) >= 18
    assert over_att["dq_is_invalid"].all()


def test_marks_above_maximum_marked_invalid(raw_datasets):
    """Marks exceeding component or total maximum are detected as invalid."""
    _, _, records_raw = raw_datasets
    summary, flagged = inspect_records_quality(records_raw)
    assert summary["marks_above_max_rows"] >= 20

    over_marks = flagged[flagged["dq_marks_above_max"]]
    assert len(over_marks) >= 20
    assert over_marks["dq_is_invalid"].all()


def test_equal_marks_receive_equal_rank(cleaned_results):
    """Students with identical marks in the same subject/semester receive identical ranks."""
    tied = cleaned_results[cleaned_results["student_id"].isin(["MAN017", "MAN018"])]
    assert len(tied) == 2
    assert tied["percentage"].nunique() == 1
    assert tied["subject_dense_rank"].nunique() == 1
    assert tied["subject_min_rank"].nunique() == 1


def test_zero_classes_conducted_no_division_by_zero(cleaned_results):
    """Zero classes conducted returns 0.0% safely without ZeroDivisionError."""
    assert compute_attendance_pct(0, 0) == 0.0
    assert compute_attendance_pct(5, 0) == 0.0
    assert compute_attendance_pct(None, 0) == 0.0

    man019 = cleaned_results[cleaned_results["student_id"] == "MAN019"].iloc[0]
    assert int(man019["classes_conducted"]) == 0
    assert float(man019["attendance_pct"]) == 0.0
    assert bool(man019["is_low_attendance"]) is False


def test_failed_student_receives_fail_grade():
    """Marks below PASS_MARK_PCT (40%) receive F grade and FAIL status."""
    below_pass = map_grade(39.0, exam_status="Present", has_missing_marks=False)
    assert below_pass["grade"] == "F"
    assert below_pass["result_status"] == "FAIL"
    assert below_pass["is_pass"] is False

    at_pass = map_grade(40.0, exam_status="Present", has_missing_marks=False)
    assert at_pass["grade"] == "C"
    assert at_pass["result_status"] == "PASS"
    assert at_pass["is_pass"] is True


def test_manual_verification_25_students_all_match(cleaned_results):
    """All 25 manually verified students match expected marks, percentage, grade, and attendance."""
    man_summary, man_details = verify_manual_students(
        cleaned_results, DATA_DIR / "manual_verification.csv"
    )
    assert man_summary["manual_verification_total"] >= 20
    assert man_summary["manual_verification_failed"] == 0, (
        f"Mismatches found:\n{man_details[~man_details['verification_passed']]}"
    )
    assert man_summary["all_manual_grades_match"] is True


def test_configurable_thresholds_override_behavior(raw_datasets):
    """Changing ThresholdConfig dynamically updates pass/fail and attendance alerting."""
    students_raw, subjects_df, records_raw = raw_datasets
    students_clean, _ = clean_students(students_raw)
    strict_cfg = ThresholdConfig(attendance_min_pct=85.0, pass_mark_pct=50.0)

    res_strict, _, _ = clean_and_transform_records(
        records_raw, students_clean, subjects_df, thresholds=strict_cfg
    )
    # MAN008 has 60% marks (PASS under 50%) and 85% attendance (NOT flagged under <85%)
    m008 = res_strict[res_strict["student_id"] == "MAN008"].iloc[0]
    assert m008["result_status"] == "PASS"
    assert bool(m008["is_low_attendance"]) is False

    # MAN011 has 45% marks -> FAIL under 50% pass threshold
    m011 = res_strict[res_strict["student_id"] == "MAN011"].iloc[0]
    assert m011["grade"] == "F"
    assert m011["result_status"] == "FAIL"

    # MAN003 has 75% attendance -> flagged under 85% threshold
    m003 = res_strict[res_strict["student_id"] == "MAN003"].iloc[0]
    assert bool(m003["is_low_attendance"]) is True


def test_analytics_outliers_and_alerts_generation(cleaned_results):
    """Verify analytics summaries, IQR/Z-score outlier columns, and alert categories."""
    assert {"is_outlier_iqr", "is_outlier_zscore", "z_score"}.issubset(cleaned_results.columns)
    analytics_data = compute_all_analytics(cleaned_results)
    alerts_data = generate_alerts(
        cleaned_results,
        analytics_data["student_semester_comparison"],
        analytics_data["subject_analytics"],
    )
    assert len(analytics_data["top_10_overall"]) >= 10
    assert len(analytics_data["department_summary"]) == 5
    assert len(analytics_data["attendance_bands"]) == 3
    assert set(alerts_data["all_alerts"]["alert_type"].unique()).issuperset(
        {
            "LOW_ATTENDANCE",
            "CRITICAL_ATTENDANCE",
            "ACADEMIC_WARNING",
            "EXCELLENT_PERFORMANCE",
            "MISSING_MARKS",
            "ABSENT_IN_EXAM",
            "PERFORMANCE_DECLINE",
        }
    )


def test_oracle_dry_run_and_sql_scripts_present():
    """Verify Oracle batch loader dry-run and presence of all 8 SQL scripts."""
    dry = load_all_to_oracle(dry_run=True)
    assert dry["status"] == "DRY_RUN_OK"
    assert dry["batch_counts"]["students"] >= 570
    assert dry["batch_counts"]["marks"] > 20000

    expected_sql = [
        "01_schema.sql",
        "02_constraints.sql",
        "03_functions.sql",
        "04_procedures.sql",
        "05_triggers.sql",
        "06_views.sql",
        "07_analytics_queries.sql",
        "08_tests.sql",
    ]
    for fname in expected_sql:
        path = SQL_DIR / fname
        assert path.exists() and path.stat().st_size > 200
