"""
Phase 3: Core Academic & Attendance Analytics Module.

Implements pandas groupby/agg summaries, RANK/DENSE_RANK with tie handling,
department/class/subject averages, pass %, difficulty ratings, backlog & failure
analysis, semester-over-semester improvement/decline & rank comparison,
and attendance-band vs average marks analysis.
"""

from __future__ import annotations

import pandas as pd

from config import THRESHOLDS, ThresholdConfig, categorize_performance, get_logger

logger = get_logger("analytics")


def compute_student_overall_summary(
    results_df: pd.DataFrame,
    thresholds: ThresholdConfig = THRESHOLDS,
) -> pd.DataFrame:
    """Aggregate overall student-level metrics and assign overall rank with ties."""
    valid = results_df[results_df["percentage"].notna()].copy()

    agg = (
        valid.groupby(["student_id", "name", "department", "class", "section"], as_index=False)
        .agg(
            subjects_evaluated=("subject_code", "count"),
            total_marks_obtained=("total_marks", "sum"),
            total_max_marks=("max_total_marks", "sum"),
            overall_avg_pct=("percentage", "mean"),
            overall_avg_attendance=("attendance_pct", "mean"),
            total_grade_points=("grade_points", "mean"),
        )
    )

    backlogs = (
        results_df.assign(
            is_fail=results_df["result_status"] == "FAIL",
            is_absent=results_df["result_status"] == "ABSENT",
            is_missing=results_df["result_status"] == "MISSING_MARKS",
        )
        .groupby("student_id", as_index=False)
        .agg(
            failed_count=("is_fail", "sum"),
            absent_count=("is_absent", "sum"),
            missing_count=("is_missing", "sum"),
        )
    )

    merged = agg.merge(backlogs, on="student_id", how="left")
    merged["total_backlogs"] = merged["failed_count"] + merged["absent_count"]
    merged["overall_avg_pct"] = merged["overall_avg_pct"].round(2)
    merged["overall_avg_attendance"] = merged["overall_avg_attendance"].round(2)
    merged["cgpa_10pt"] = merged["total_grade_points"].round(2)
    merged["performance_category"] = merged["overall_avg_pct"].apply(
        lambda p: categorize_performance(p, thresholds)
    )

    # Only eligible (zero backlog) students compete for official rank; others ranked after or flagged
    eligible_mask = merged["total_backlogs"] == 0
    merged["overall_dense_rank"] = pd.NA
    merged["overall_min_rank"] = pd.NA
    merged.loc[eligible_mask, "overall_dense_rank"] = (
        merged.loc[eligible_mask, "overall_avg_pct"].rank(method="dense", ascending=False).astype(int)
    )
    merged.loc[eligible_mask, "overall_min_rank"] = (
        merged.loc[eligible_mask, "overall_avg_pct"].rank(method="min", ascending=False).astype(int)
    )

    merged["dept_dense_rank"] = pd.NA
    merged.loc[eligible_mask, "dept_dense_rank"] = (
        merged.loc[eligible_mask]
        .groupby("department")["overall_avg_pct"]
        .rank(method="dense", ascending=False)
        .astype(int)
    )

    return merged.sort_values(
        by=["overall_dense_rank", "overall_avg_pct", "student_id"],
        ascending=[True, False, True],
        na_position="last",
    ).reset_index(drop=True)


def compute_toppers_and_lowest(student_summary: pd.DataFrame, results_df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Compute Top 10 overall, department toppers, subject toppers, and lowest performers."""
    eligible = student_summary[student_summary["overall_dense_rank"].notna()].copy()
    top_10 = eligible[eligible["overall_dense_rank"] <= 10].copy()

    dept_toppers = (
        eligible[eligible["dept_dense_rank"] <= 3]
        .sort_values(["department", "dept_dense_rank", "student_id"])
        .reset_index(drop=True)
    )

    valid_sub = results_df[results_df["percentage"].notna()].copy()
    sub_toppers = (
        valid_sub[valid_sub["subject_dense_rank"] == 1]
        .sort_values(["semester", "subject_code", "student_id"])
        [
            [
                "semester", "department", "subject_code", "subject_name",
                "student_id", "name", "total_marks", "max_total_marks",
                "percentage", "grade", "subject_dense_rank", "subject_min_rank",
            ]
        ]
        .reset_index(drop=True)
    )

    lowest_performers = (
        student_summary.sort_values(["overall_avg_pct", "student_id"], ascending=[True, True])
        .head(15)
        .reset_index(drop=True)
    )

    return {
        "top_10_overall": top_10,
        "department_toppers": dept_toppers,
        "subject_toppers": sub_toppers,
        "lowest_performers": lowest_performers,
    }


def compute_department_and_class_summary(results_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute department-level and class/section-level aggregate KPIs."""
    dept_df = (
        results_df.assign(
            is_pass_num=(results_df["result_status"] == "PASS").astype(int),
            is_fail_num=(results_df["result_status"] == "FAIL").astype(int),
            is_absent_num=(results_df["result_status"] == "ABSENT").astype(int),
            is_low_att_num=results_df["is_low_attendance"].astype(int),
        )
        .groupby("department", as_index=False)
        .agg(
            total_students=("student_id", "nunique"),
            total_evaluations=("subject_code", "count"),
            avg_percentage=("percentage", "mean"),
            median_percentage=("percentage", "median"),
            avg_attendance_pct=("attendance_pct", "mean"),
            pass_count=("is_pass_num", "sum"),
            fail_count=("is_fail_num", "sum"),
            absent_count=("is_absent_num", "sum"),
            low_attendance_records=("is_low_att_num", "sum"),
        )
    )
    dept_df["avg_percentage"] = dept_df["avg_percentage"].round(2)
    dept_df["median_percentage"] = dept_df["median_percentage"].round(2)
    dept_df["avg_attendance_pct"] = dept_df["avg_attendance_pct"].round(2)
    dept_df["pass_percentage"] = (dept_df["pass_count"] * 100.0 / dept_df["total_evaluations"]).round(2)

    class_df = (
        results_df.assign(is_pass_num=(results_df["result_status"] == "PASS").astype(int))
        .groupby(["department", "class", "section"], as_index=False)
        .agg(
            total_students=("student_id", "nunique"),
            total_evaluations=("subject_code", "count"),
            avg_percentage=("percentage", "mean"),
            avg_attendance_pct=("attendance_pct", "mean"),
            pass_count=("is_pass_num", "sum"),
        )
    )
    class_df["avg_percentage"] = class_df["avg_percentage"].round(2)
    class_df["avg_attendance_pct"] = class_df["avg_attendance_pct"].round(2)
    class_df["pass_percentage"] = (class_df["pass_count"] * 100.0 / class_df["total_evaluations"]).round(2)

    return dept_df.sort_values("avg_percentage", ascending=False), class_df


def compute_grade_distribution(results_df: pd.DataFrame) -> pd.DataFrame:
    """Compute overall and department-wise grade distribution."""
    grade_order = ["O", "A+", "A", "B+", "B", "C", "F", "AB", "INC"]
    dist = (
        results_df.groupby(["department", "grade"], as_index=False)
        .agg(record_count=("student_id", "count"))
    )
    dept_totals = dist.groupby("department")["record_count"].transform("sum")
    dist["pct_within_dept"] = (dist["record_count"] * 100.0 / dept_totals).round(2)
    dist["grade_sort"] = dist["grade"].map({g: i for i, g in enumerate(grade_order)}).fillna(99)
    return dist.sort_values(["department", "grade_sort"]).drop(columns=["grade_sort"]).reset_index(drop=True)


def compute_subject_analytics(
    results_df: pd.DataFrame,
    thresholds: ThresholdConfig = THRESHOLDS,
) -> pd.DataFrame:
    """Compute subject-wise averages, pass rates, and subject difficulty ratings."""
    sub_df = (
        results_df.assign(
            is_pass_num=(results_df["result_status"] == "PASS").astype(int),
            is_fail_num=(results_df["result_status"] == "FAIL").astype(int),
        )
        .groupby(["department", "semester", "subject_code", "subject_name", "credits"], as_index=False)
        .agg(
            enrolled_students=("student_id", "count"),
            avg_percentage=("percentage", "mean"),
            std_percentage=("percentage", "std"),
            avg_attendance_pct=("attendance_pct", "mean"),
            pass_count=("is_pass_num", "sum"),
            fail_count=("is_fail_num", "sum"),
        )
    )
    sub_df["avg_percentage"] = sub_df["avg_percentage"].round(2)
    sub_df["std_percentage"] = sub_df["std_percentage"].round(2)
    sub_df["avg_attendance_pct"] = sub_df["avg_attendance_pct"].round(2)
    sub_df["pass_percentage"] = (sub_df["pass_count"] * 100.0 / sub_df["enrolled_students"]).round(2)

    def _difficulty(avg_pct: float) -> str:
        if pd.isna(avg_pct):
            return "UNKNOWN"
        if avg_pct < thresholds.low_subject_avg_pct:
            return "HIGH_DIFFICULTY"
        if avg_pct < 70.0:
            return "MODERATE_DIFFICULTY"
        return "NORMAL"

    sub_df["difficulty_rating"] = sub_df["avg_percentage"].apply(_difficulty)
    return sub_df.sort_values("avg_percentage", ascending=True).reset_index(drop=True)


def compute_semester_comparison(
    results_df: pd.DataFrame,
    thresholds: ThresholdConfig = THRESHOLDS,
) -> dict[str, pd.DataFrame]:
    """Track semester-over-semester student trajectory, rank shifts, and overall sem trends."""
    valid = results_df[results_df["percentage"].notna()].copy()
    stu_sem = (
        valid.groupby(["student_id", "name", "department", "semester"], as_index=False)
        .agg(
            sem_avg_pct=("percentage", "mean"),
            sem_avg_attendance=("attendance_pct", "mean"),
            subjects_count=("subject_code", "count"),
        )
    )
    stu_sem["sem_avg_pct"] = stu_sem["sem_avg_pct"].round(2)
    stu_sem["sem_avg_attendance"] = stu_sem["sem_avg_attendance"].round(2)
    stu_sem["dept_sem_rank"] = (
        stu_sem.groupby(["semester", "department"])["sem_avg_pct"]
        .rank(method="dense", ascending=False)
        .astype(int)
    )

    stu_sem = stu_sem.sort_values(["student_id", "semester"]).reset_index(drop=True)
    stu_sem["prev_sem_avg_pct"] = stu_sem.groupby("student_id")["sem_avg_pct"].shift(1)
    stu_sem["prev_dept_sem_rank"] = stu_sem.groupby("student_id")["dept_sem_rank"].shift(1)
    stu_sem["pct_change"] = (stu_sem["sem_avg_pct"] - stu_sem["prev_sem_avg_pct"]).round(2)
    stu_sem["rank_improvement"] = stu_sem["prev_dept_sem_rank"] - stu_sem["dept_sem_rank"]

    def _trajectory(delta: float) -> str:
        if pd.isna(delta):
            return "BASELINE"
        if delta <= -thresholds.decline_alert_drop_pct:
            return "SIGNIFICANT_DECLINE"
        if delta < 0:
            return "SLIGHT_DECLINE"
        if delta >= thresholds.decline_alert_drop_pct:
            return "STRONG_IMPROVEMENT"
        return "IMPROVING_OR_STABLE"

    stu_sem["trajectory_status"] = stu_sem["pct_change"].apply(_trajectory)

    overall_sem_trend = (
        results_df.assign(is_pass_num=(results_df["result_status"] == "PASS").astype(int))
        .groupby("semester", as_index=False)
        .agg(
            total_students=("student_id", "nunique"),
            avg_percentage=("percentage", "mean"),
            avg_attendance_pct=("attendance_pct", "mean"),
            pass_count=("is_pass_num", "sum"),
            total_records=("subject_code", "count"),
        )
    )
    overall_sem_trend["avg_percentage"] = overall_sem_trend["avg_percentage"].round(2)
    overall_sem_trend["avg_attendance_pct"] = overall_sem_trend["avg_attendance_pct"].round(2)
    overall_sem_trend["pass_percentage"] = (
        overall_sem_trend["pass_count"] * 100.0 / overall_sem_trend["total_records"]
    ).round(2)

    return {
        "student_semester_comparison": stu_sem,
        "overall_semester_trend": overall_sem_trend,
    }


def compute_attendance_band_analysis(
    results_df: pd.DataFrame,
    thresholds: ThresholdConfig = THRESHOLDS,
) -> pd.DataFrame:
    """Analyze average marks and pass rate across attendance bands (>90%, 75-90%, <75%)."""
    valid = results_df[(results_df["classes_conducted"] > 0) & results_df["percentage"].notna()].copy()

    def _band(att: float) -> str:
        if att > thresholds.attendance_high_band_pct:
            return f">{int(thresholds.attendance_high_band_pct)}% (High)"
        if att >= thresholds.attendance_min_pct:
            return f"{int(thresholds.attendance_min_pct)}-{int(thresholds.attendance_high_band_pct)}% (Compliant)"
        return f"<{int(thresholds.attendance_min_pct)}% (Shortage)"

    valid["attendance_band"] = valid["attendance_pct"].apply(_band)
    band_df = (
        valid.assign(is_pass_num=(valid["result_status"] == "PASS").astype(int))
        .groupby("attendance_band", as_index=False)
        .agg(
            record_count=("student_id", "count"),
            avg_attendance_pct=("attendance_pct", "mean"),
            avg_marks_pct=("percentage", "mean"),
            pass_count=("is_pass_num", "sum"),
        )
    )
    band_df["avg_attendance_pct"] = band_df["avg_attendance_pct"].round(2)
    band_df["avg_marks_pct"] = band_df["avg_marks_pct"].round(2)
    band_df["pass_rate_pct"] = (band_df["pass_count"] * 100.0 / band_df["record_count"]).round(2)
    return band_df.sort_values("avg_attendance_pct", ascending=False).reset_index(drop=True)


def compute_backlog_and_failure_analysis(results_df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Compute backlog counts per student and subject-level failure patterns."""
    failed_records = results_df[
        results_df["result_status"].isin(["FAIL", "ABSENT", "MISSING_MARKS"])
    ].copy()

    backlog_students = (
        failed_records.groupby(["student_id", "name", "department", "class"], as_index=False)
        .agg(
            total_backlogs=("subject_code", "count"),
            failed_subjects=("result_status", lambda s: int((s == "FAIL").sum())),
            absent_subjects=("result_status", lambda s: int((s == "ABSENT").sum())),
            missing_marks_subjects=("result_status", lambda s: int((s == "MISSING_MARKS").sum())),
            backlog_list=("subject_code", lambda s: ", ".join(sorted(set(s)))),
        )
        .sort_values(["total_backlogs", "student_id"], ascending=[False, True])
        .reset_index(drop=True)
    )

    perf_cat_dist = (
        results_df.groupby(["department", "performance_category"], as_index=False)
        .agg(
            record_count=("student_id", "count"),
            avg_percentage=("percentage", "mean"),
            avg_attendance_pct=("attendance_pct", "mean"),
        )
    )
    perf_cat_dist["avg_percentage"] = perf_cat_dist["avg_percentage"].round(2)
    perf_cat_dist["avg_attendance_pct"] = perf_cat_dist["avg_attendance_pct"].round(2)

    return {
        "failed_records": failed_records,
        "backlog_students": backlog_students,
        "performance_category_dist": perf_cat_dist,
    }


def compute_all_analytics(
    results_df: pd.DataFrame,
    thresholds: ThresholdConfig = THRESHOLDS,
) -> dict[str, pd.DataFrame]:
    """Run all Phase 3 analytical computations and return a dictionary of DataFrames."""
    student_summary = compute_student_overall_summary(results_df, thresholds)
    toppers = compute_toppers_and_lowest(student_summary, results_df)
    dept_summary, class_summary = compute_department_and_class_summary(results_df)
    grade_dist = compute_grade_distribution(results_df)
    subject_summary = compute_subject_analytics(results_df, thresholds)
    sem_comp = compute_semester_comparison(results_df, thresholds)
    att_bands = compute_attendance_band_analysis(results_df, thresholds)
    backlogs = compute_backlog_and_failure_analysis(results_df)

    logger.info(
        "Computed analytics for %d student-subject rows across %d unique students.",
        len(results_df),
        len(student_summary),
    )

    return {
        "student_summary": student_summary,
        "department_summary": dept_summary,
        "class_summary": class_summary,
        "grade_distribution": grade_dist,
        "subject_analytics": subject_summary,
        "attendance_bands": att_bands,
        **toppers,
        **sem_comp,
        **backlogs,
    }
