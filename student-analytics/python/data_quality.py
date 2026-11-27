"""
Phase 3: Automated Data-Quality Checker & Grade Verification Module.

Detects:
- Duplicate student IDs & duplicate (student_id, semester, subject_code) records
- Missing student IDs
- Marks exceeding maximum limits or negative marks
- Attendance > 100% (classes_attended > classes_conducted)
- Negative attendance
- Zero classes conducted (safe division-by-zero edge case)
- Missing mark components while exam_status == 'Present'

Also verifies computed grades against data/manual_verification.csv.
"""

from __future__ import annotations

import json
from typing import Any

import pandas as pd

from config import (
    DATA_CLEANED_DIR,
    DATA_DIR,
    DATA_RAW_DIR,
    REPORTS_DIR,
    ensure_directories,
    get_logger,
)

logger = get_logger("data_quality")


def inspect_students_quality(students_raw: pd.DataFrame) -> dict[str, Any]:
    """Inspect students_raw.csv for missing IDs and duplicate student IDs."""
    missing_id_mask = students_raw["student_id"].isna() | (
        students_raw["student_id"].astype(str).str.strip() == ""
    )
    non_null_ids = students_raw.loc[~missing_id_mask, "student_id"]
    dup_id_mask = students_raw["student_id"].duplicated(keep="first") & (~missing_id_mask)

    return {
        "raw_student_rows": int(len(students_raw)),
        "missing_student_id_rows": int(missing_id_mask.sum()),
        "duplicate_student_id_rows": int(dup_id_mask.sum()),
        "unique_valid_students": int(non_null_ids.nunique()),
    }


def inspect_records_quality(records_raw: pd.DataFrame) -> tuple[dict[str, Any], pd.DataFrame]:
    """Run all row-level data-quality checks on academic_records_raw.csv.

    Returns:
        summary: dictionary of quality metrics
        flagged_df: DataFrame of all rows with quality issue flags
    """
    df = records_raw.copy()

    missing_sid = df["student_id"].isna() | (df["student_id"].astype(str).str.strip() == "")
    dup_record = (~missing_sid) & df.duplicated(
        subset=["student_id", "semester", "subject_code"], keep="first"
    )

    present_mask = df["exam_status"].astype(str).str.strip().str.title() == "Present"
    mark_cols = ["internal_marks", "external_marks", "assignment_marks", "practical_marks"]

    missing_marks = present_mask & df[mark_cols].isna().any(axis=1)

    marks_above_max = (
        (df["internal_marks"].fillna(0) > df["max_internal"])
        | (df["external_marks"].fillna(0) > df["max_external"])
        | (df["assignment_marks"].fillna(0) > df["max_assignment"])
        | (df["practical_marks"].fillna(0) > df["max_practical"])
        | (
            df[mark_cols].fillna(0).sum(axis=1) > df["max_total_marks"]
        )
    )

    negative_marks = (
        (df["internal_marks"].fillna(0) < 0)
        | (df["external_marks"].fillna(0) < 0)
        | (df["assignment_marks"].fillna(0) < 0)
        | (df["practical_marks"].fillna(0) < 0)
    )

    negative_attendance = (df["classes_conducted"] < 0) | (df["classes_attended"] < 0)
    zero_classes = df["classes_conducted"] == 0
    attendance_above_100 = (df["classes_conducted"] > 0) & (
        df["classes_attended"] > df["classes_conducted"]
    )

    # Hard invalid records (violate schema domain / integrity rules)
    hard_invalid_mask = (
        missing_sid
        | dup_record
        | marks_above_max
        | negative_marks
        | negative_attendance
        | attendance_above_100
    )

    # Any quality issue including missing marks and zero classes conducted
    any_issue_mask = hard_invalid_mask | missing_marks | zero_classes

    df["dq_missing_student_id"] = missing_sid
    df["dq_duplicate_record"] = dup_record
    df["dq_missing_marks"] = missing_marks
    df["dq_marks_above_max"] = marks_above_max
    df["dq_negative_marks"] = negative_marks
    df["dq_negative_attendance"] = negative_attendance
    df["dq_attendance_above_100"] = attendance_above_100
    df["dq_zero_classes_conducted"] = zero_classes
    df["dq_is_invalid"] = hard_invalid_mask

    missing_values_total = int(df[records_raw.columns].isna().sum().sum())

    summary = {
        "total_records_received": int(len(df)),
        "valid_records": int((~hard_invalid_mask).sum()),
        "invalid_records": int(hard_invalid_mask.sum()),
        "missing_values_total_cells": missing_values_total,
        "missing_student_ids": int(missing_sid.sum()),
        "duplicate_record_keys": int(dup_record.sum()),
        "missing_marks_rows": int(missing_marks.sum()),
        "marks_above_max_rows": int(marks_above_max.sum()),
        "negative_marks_rows": int(negative_marks.sum()),
        "attendance_above_100_rows": int(attendance_above_100.sum()),
        "negative_attendance_rows": int(negative_attendance.sum()),
        "zero_classes_conducted_rows": int(zero_classes.sum()),
    }

    flagged_df = df[any_issue_mask].copy()
    return summary, flagged_df


def verify_manual_students(
    results_df: pd.DataFrame,
    manual_path: str | Any = None,
) -> tuple[dict[str, Any], pd.DataFrame]:
    """Compare cleaned & graded results against data/manual_verification.csv."""
    path = manual_path or (DATA_DIR / "manual_verification.csv")
    expected_df = pd.read_csv(path)

    merged = expected_df.merge(
        results_df[
            [
                "student_id",
                "subject_code",
                "semester",
                "total_marks",
                "percentage",
                "grade",
                "result_status",
                "attendance_pct",
                "is_low_attendance",
            ]
        ],
        on=["student_id", "subject_code", "semester"],
        how="left",
    )

    def _row_matches(row: pd.Series) -> bool:
        grade_ok = row["grade"] == row["expected_grade"]
        status_ok = row["result_status"] == row["expected_result_status"]
        att_ok = abs(float(row["attendance_pct"]) - float(row["expected_attendance_pct"])) < 0.01
        low_att_ok = bool(row["is_low_attendance"]) == bool(row["expected_low_attendance_flag"])
        if pd.isna(row["expected_percentage"]):
            pct_ok = pd.isna(row["percentage"])
        else:
            pct_ok = (
                pd.notna(row["percentage"])
                and abs(float(row["percentage"]) - float(row["expected_percentage"])) < 0.01
            )
        return bool(grade_ok and status_ok and att_ok and low_att_ok and pct_ok)

    merged["verification_passed"] = merged.apply(_row_matches, axis=1)
    total_cases = int(len(merged))
    passed_cases = int(merged["verification_passed"].sum())

    summary = {
        "manual_verification_total": total_cases,
        "manual_verification_passed": passed_cases,
        "manual_verification_failed": total_cases - passed_cases,
        "all_manual_grades_match": passed_cases == total_cases,
    }
    return summary, merged


def build_data_quality_report(
    students_raw: pd.DataFrame,
    records_raw: pd.DataFrame,
    cleaning_stats: dict[str, int] | None = None,
    results_df: pd.DataFrame | None = None,
) -> tuple[dict[str, Any], pd.DataFrame]:
    """Assemble and save the full Data-Quality Report (JSON + CSV)."""
    ensure_directories()
    stu_quality = inspect_students_quality(students_raw)
    rec_quality, flagged_df = inspect_records_quality(records_raw)

    report: dict[str, Any] = {
        **stu_quality,
        **rec_quality,
        "corrected_records": int((cleaning_stats or {}).get("corrected_records", 0)),
        "dropped_missing_student_id_records": int((cleaning_stats or {}).get("dropped_missing_student_id", 0)),
        "dropped_duplicate_records": int((cleaning_stats or {}).get("dropped_duplicates", 0)),
        "final_cleaned_records": int((cleaning_stats or {}).get("final_cleaned_records", 0)),
    }

    if results_df is not None:
        man_summary, man_details = verify_manual_students(results_df)
        report.update(man_summary)
        man_details.to_csv(REPORTS_DIR / "manual_grade_verification_results.csv", index=False)

    # Tabular Data-Quality summary for CSV/Excel reporting
    rows = [{"metric": k, "value": v} for k, v in report.items()]
    dq_table = pd.DataFrame(rows)

    dq_table.to_csv(REPORTS_DIR / "data_quality_report.csv", index=False)
    (REPORTS_DIR / "data_quality_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    flagged_df.to_csv(DATA_CLEANED_DIR / "data_quality_flagged_rows.csv", index=False)
    logger.info(
        "Data-Quality Report generated: %d received, %d valid, %d invalid, %d duplicates, %d corrected.",
        report["total_records_received"],
        report["valid_records"],
        report["invalid_records"],
        report["duplicate_record_keys"] + report["duplicate_student_id_rows"],
        report["corrected_records"],
    )
    return report, dq_table


if __name__ == "__main__":
    stu_df = pd.read_csv(DATA_RAW_DIR / "students_raw.csv")
    rec_df = pd.read_csv(DATA_RAW_DIR / "academic_records_raw.csv")
    res_path = DATA_CLEANED_DIR / "student_results_cleaned.csv"
    res_df = pd.read_csv(res_path) if res_path.exists() else None
    build_data_quality_report(stu_df, rec_df, results_df=res_df)
