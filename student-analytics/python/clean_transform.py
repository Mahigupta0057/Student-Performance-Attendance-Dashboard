"""
Phase 3: Data Cleaning, Transformation, Ranking, and Outlier Detection Module.

Implements:
- CSV import (pd.read_csv)
- Cleaning (dropna, drop_duplicates, range correction with auditability)
- Merging (pd.merge)
- Safe attendance % & total/percentage calculations
- Configurable grade mapping & performance categorization
- Ranking with tie handling (dense & min methods)
- Outlier detection using IQR and Z-score
- Export of cleaned tables and Power BI star-schema CSVs to data/cleaned/
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from config import (
    DATA_CLEANED_DIR,
    DATA_RAW_DIR,
    DEPARTMENTS,
    THRESHOLDS,
    ThresholdConfig,
    categorize_performance,
    compute_attendance_pct,
    ensure_directories,
    get_logger,
    map_grade,
)
from data_quality import build_data_quality_report

logger = get_logger("clean_transform")


def clean_students(students_raw: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Clean student master table using dropna and drop_duplicates."""
    df = students_raw.copy()
    initial_count = len(df)
    df["student_id"] = df["student_id"].astype("string").str.strip()
    df = df.dropna(subset=["student_id"])
    df = df[df["student_id"] != ""]
    after_dropna = len(df)
    df = df.drop_duplicates(subset=["student_id"], keep="first").reset_index(drop=True)
    stats = {
        "students_raw": initial_count,
        "students_dropped_na": initial_count - after_dropna,
        "students_dropped_dups": after_dropna - len(df),
        "students_cleaned": len(df),
    }
    return df, stats


def clean_and_transform_records(
    records_raw: pd.DataFrame,
    students_clean: pd.DataFrame,
    subjects_df: pd.DataFrame,
    thresholds: ThresholdConfig = THRESHOLDS,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Clean academic records, merge dimensions, compute grades, ranks, and outliers."""
    df = records_raw.copy()
    initial_count = len(df)

    # 1. Drop records with missing student_id
    df["student_id"] = df["student_id"].astype("string").str.strip()
    df = df.dropna(subset=["student_id"])
    df = df[df["student_id"] != ""]
    dropped_missing_sid = initial_count - len(df)

    # 2. Drop duplicate (student_id, semester, subject_code)
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["student_id", "semester", "subject_code"], keep="first").copy()
    dropped_dups = before_dedup - len(df)

    # 3. Merge authoritative student & subject metadata via pd.merge
    df = df.drop(
        columns=["name", "department", "class", "section", "subject_name", "credits",
                 "max_internal", "max_external", "max_assignment", "max_practical", "max_total_marks"],
        errors="ignore",
    )
    df = pd.merge(
        df,
        students_clean[["student_id", "name", "department", "class", "section"]],
        on="student_id",
        how="inner",
    )
    df = pd.merge(
        df,
        subjects_df[
            [
                "subject_code", "subject_name", "credits",
                "max_internal", "max_external", "max_assignment",
                "max_practical", "max_total_marks",
            ]
        ],
        on="subject_code",
        how="inner",
    )

    # 4. Detect & correct out-of-range marks and attendance anomalies
    df["exam_status"] = df["exam_status"].astype(str).str.strip().str.title()
    df["cleaning_action"] = "NONE"

    corrected_mask = pd.Series(False, index=df.index)

    # Correct marks > component max or < 0 (preserving NaN as missing marks)
    comp_pairs = [
        ("internal_marks", "max_internal"),
        ("external_marks", "max_external"),
        ("assignment_marks", "max_assignment"),
        ("practical_marks", "max_practical"),
    ]
    for mark_col, max_col in comp_pairs:
        over_mask = df[mark_col].notna() & (df[mark_col] > df[max_col])
        neg_mask = df[mark_col].notna() & (df[mark_col] < 0)
        if over_mask.any():
            df.loc[over_mask, mark_col] = df.loc[over_mask, max_col]
            corrected_mask |= over_mask
        if neg_mask.any():
            df.loc[neg_mask, mark_col] = 0.0
            corrected_mask |= neg_mask

    # Correct negative attendance & attendance > conducted
    neg_cond = df["classes_conducted"] < 0
    if neg_cond.any():
        df.loc[neg_cond, "classes_conducted"] = 0
        corrected_mask |= neg_cond

    neg_att = df["classes_attended"] < 0
    if neg_att.any():
        df.loc[neg_att, "classes_attended"] = 0
        corrected_mask |= neg_att

    over_att = df["classes_attended"] > df["classes_conducted"]
    if over_att.any():
        df.loc[over_att, "classes_attended"] = df.loc[over_att, "classes_conducted"]
        corrected_mask |= over_att

    df.loc[corrected_mask, "cleaning_action"] = "RANGE_CORRECTED"

    # 5. Identify missing marks while Present
    mark_cols = ["internal_marks", "external_marks", "assignment_marks", "practical_marks"]
    present_mask = df["exam_status"] == "Present"
    df["is_missing_marks"] = present_mask & df[mark_cols].isna().any(axis=1)

    # 6. Calculate total_marks, percentage, and attendance_pct safely
    df["total_marks"] = np.where(
        present_mask & (~df["is_missing_marks"]),
        df[mark_cols].sum(axis=1).round(2),
        np.nan,
    )
    df["percentage"] = np.where(
        df["total_marks"].notna() & (df["max_total_marks"] > 0),
        ((df["total_marks"] / df["max_total_marks"]) * 100.0).round(2),
        np.nan,
    )

    df["attendance_pct"] = [
        compute_attendance_pct(att, cond)
        for att, cond in zip(df["classes_attended"], df["classes_conducted"])
    ]
    df["zero_classes_flag"] = df["classes_conducted"] == 0
    # Strictly < 75% (or configurable threshold); exact 75% is NOT flagged
    df["is_low_attendance"] = (df["classes_conducted"] > 0) & (
        df["attendance_pct"] < thresholds.attendance_min_pct
    )
    df["is_critical_attendance"] = (df["classes_conducted"] > 0) & (
        df["attendance_pct"] < thresholds.attendance_critical_pct
    )

    # 7. Map grades, result_status, grade_points, performance_category
    grade_results = [
        map_grade(
            None if pd.isna(pct) else float(pct),
            exam_status=status,
            has_missing_marks=bool(miss),
            thresholds=thresholds,
        )
        for pct, status, miss in zip(df["percentage"], df["exam_status"], df["is_missing_marks"])
    ]
    df["grade"] = [g["grade"] for g in grade_results]
    df["result_status"] = [g["result_status"] for g in grade_results]
    df["grade_points"] = [g["grade_points"] for g in grade_results]
    df["is_pass"] = [g["is_pass"] for g in grade_results]
    df["performance_category"] = [
        categorize_performance(None if pd.isna(p) else float(p), thresholds)
        for p in df["percentage"]
    ]

    # 8. Ranking with tie handling (dense & min) within (semester, subject_code)
    df["subject_dense_rank"] = (
        df.groupby(["semester", "subject_code"])["percentage"]
        .rank(method="dense", ascending=False)
    )
    df["subject_min_rank"] = (
        df.groupby(["semester", "subject_code"])["percentage"]
        .rank(method="min", ascending=False)
    )

    # 9. Outlier detection (IQR & Z-score per subject_code)
    df = detect_outliers(df)
    outliers_df = df[df["is_outlier_iqr"] | df["is_outlier_zscore"]].copy()

    cleaning_stats = {
        "dropped_missing_student_id": int(dropped_missing_sid),
        "dropped_duplicates": int(dropped_dups),
        "corrected_records": int(corrected_mask.sum()),
        "final_cleaned_records": int(len(df)),
    }

    return df, outliers_df, cleaning_stats


def detect_outliers(df: pd.DataFrame) -> pd.DataFrame:
    """Flag statistical score outliers per subject using IQR and Z-score methods."""
    out = df.copy()
    valid_pct = out["percentage"].notna()

    q1 = out.loc[valid_pct].groupby("subject_code")["percentage"].transform(lambda s: s.quantile(0.25))
    q3 = out.loc[valid_pct].groupby("subject_code")["percentage"].transform(lambda s: s.quantile(0.75))
    iqr = q3 - q1
    mean_s = out.loc[valid_pct].groupby("subject_code")["percentage"].transform("mean")
    std_s = out.loc[valid_pct].groupby("subject_code")["percentage"].transform("std").replace(0, np.nan)

    out["z_score"] = np.nan
    out.loc[valid_pct, "z_score"] = ((out.loc[valid_pct, "percentage"] - mean_s) / std_s).round(3)

    out["is_outlier_iqr"] = False
    out.loc[valid_pct, "is_outlier_iqr"] = (
        (out.loc[valid_pct, "percentage"] < (q1 - 1.5 * iqr))
        | (out.loc[valid_pct, "percentage"] > (q3 + 1.5 * iqr))
    )
    out["is_outlier_zscore"] = False
    out.loc[valid_pct, "is_outlier_zscore"] = out.loc[valid_pct, "z_score"].abs() > 2.5
    return out


def export_cleaned_datasets(
    students_clean: pd.DataFrame,
    subjects_df: pd.DataFrame,
    results_df: pd.DataFrame,
    outliers_df: pd.DataFrame,
) -> None:
    """Export cleaned normalized tables and Power BI star-schema CSVs."""
    ensure_directories()

    # Normalized cleaned tables matching Oracle schema
    students_clean.to_csv(DATA_CLEANED_DIR / "students_cleaned.csv", index=False)
    subjects_df.to_csv(DATA_CLEANED_DIR / "subjects_cleaned.csv", index=False)

    marks_cols = [
        "student_id", "subject_code", "semester",
        "internal_marks", "external_marks", "assignment_marks", "practical_marks",
        "max_total_marks", "exam_status", "is_missing_marks", "total_marks", "percentage",
    ]
    results_df[marks_cols].to_csv(DATA_CLEANED_DIR / "marks_cleaned.csv", index=False)

    att_cols = [
        "student_id", "subject_code", "semester",
        "classes_conducted", "classes_attended", "attendance_pct",
    ]
    results_df[att_cols].to_csv(DATA_CLEANED_DIR / "attendance_cleaned.csv", index=False)
    results_df.to_csv(DATA_CLEANED_DIR / "student_results_cleaned.csv", index=False)
    outliers_df.to_csv(DATA_CLEANED_DIR / "outliers_detected.csv", index=False)

    # Power BI Star Schema CSV Exports
    dim_dept = pd.DataFrame(
        [{"dept_code": k, "dept_name": v} for k, v in DEPARTMENTS.items()]
    )
    dim_dept.to_csv(DATA_CLEANED_DIR / "pbi_dim_department.csv", index=False)
    students_clean.rename(columns={"department": "dept_code", "class": "class_name", "section": "section_code"}).to_csv(
        DATA_CLEANED_DIR / "pbi_dim_student.csv", index=False
    )
    subjects_df.rename(columns={"department": "dept_code"}).to_csv(
        DATA_CLEANED_DIR / "pbi_dim_subject.csv", index=False
    )
    pd.DataFrame([{"semester": s, "semester_label": f"Semester {s}"} for s in range(1, 7)]).to_csv(
        DATA_CLEANED_DIR / "pbi_dim_semester.csv", index=False
    )

    fact_cols = [
        "student_id", "department", "subject_code", "semester",
        "internal_marks", "external_marks", "assignment_marks", "practical_marks",
        "total_marks", "max_total_marks", "percentage", "grade", "grade_points",
        "result_status", "classes_conducted", "classes_attended", "attendance_pct",
        "performance_category", "is_low_attendance", "is_critical_attendance",
        "is_pass", "is_missing_marks", "is_outlier_iqr", "is_outlier_zscore",
    ]
    fact_df = results_df[fact_cols].rename(columns={"department": "dept_code"}).copy()
    fact_df.insert(0, "result_id", range(1, len(fact_df) + 1))
    fact_df.to_csv(DATA_CLEANED_DIR / "pbi_fact_academic_performance.csv", index=False)

    logger.info("Exported cleaned & Power BI star-schema CSVs to %s", DATA_CLEANED_DIR)


def run_clean_transform() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Execute full cleaning, transformation, outlier detection, and data-quality reporting."""
    ensure_directories()
    students_raw = pd.read_csv(DATA_RAW_DIR / "students_raw.csv")
    subjects_df = pd.read_csv(DATA_RAW_DIR / "subjects_raw.csv")
    records_raw = pd.read_csv(DATA_RAW_DIR / "academic_records_raw.csv")

    students_clean, _ = clean_students(students_raw)
    results_df, outliers_df, cleaning_stats = clean_and_transform_records(
        records_raw, students_clean, subjects_df
    )
    export_cleaned_datasets(students_clean, subjects_df, results_df, outliers_df)

    dq_report, _ = build_data_quality_report(
        students_raw, records_raw, cleaning_stats=cleaning_stats, results_df=results_df
    )
    return results_df, outliers_df, dq_report


if __name__ == "__main__":
    run_clean_transform()
