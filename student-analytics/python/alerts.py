"""
Phase 3: Configurable Alert Generation Module.

Thresholds are read from config.THRESHOLDS (never hardcoded; institutional
rules take priority). Generates:
- Low attendance alerts (< 75% and >= 60%; exact 75% is NOT flagged)
- Critical attendance alerts (< 60%)
- Academic warning / failed-student alerts (< pass mark)
- Excellent performance alerts (> 90%)
- Missing marks alerts
- Absent in exam alerts
- Performance decline alerts (semester-over-semester drop >= decline threshold)
- Subject-wise warning report
- Consolidated students-requiring-academic-support list
"""

from __future__ import annotations

import pandas as pd

from config import THRESHOLDS, ThresholdConfig, get_logger

logger = get_logger("alerts")


def generate_alerts(
    results_df: pd.DataFrame,
    sem_comparison_df: pd.DataFrame,
    subject_analytics_df: pd.DataFrame,
    thresholds: ThresholdConfig = THRESHOLDS,
) -> dict[str, pd.DataFrame]:
    """Generate all configurable threshold-based academic & attendance alert DataFrames."""
    valid_att = results_df[results_df["classes_conducted"] > 0].copy()

    # 1. Critical Attendance (< 60%)
    critical_att = valid_att[valid_att["attendance_pct"] < thresholds.attendance_critical_pct].copy()
    critical_att["alert_type"] = "CRITICAL_ATTENDANCE"
    critical_att["severity"] = "CRITICAL"
    critical_att["threshold_value"] = thresholds.attendance_critical_pct

    # 2. Low Attendance (60% <= att < 75%; strictly < 75%, exact 75% NOT flagged)
    low_att_only = valid_att[
        (valid_att["attendance_pct"] >= thresholds.attendance_critical_pct)
        & (valid_att["attendance_pct"] < thresholds.attendance_min_pct)
    ].copy()
    low_att_only["alert_type"] = "LOW_ATTENDANCE"
    low_att_only["severity"] = "WARNING"
    low_att_only["threshold_value"] = thresholds.attendance_min_pct

    # Combined attendance shortage list (< 75%)
    attendance_shortage_list = pd.concat([critical_att, low_att_only], ignore_index=True).sort_values(
        ["attendance_pct", "student_id"]
    )

    # 3. Failed Students / Academic Warning (< pass mark)
    failed_list = results_df[results_df["result_status"] == "FAIL"].copy()
    failed_list["alert_type"] = "ACADEMIC_WARNING"
    failed_list["severity"] = "HIGH"
    failed_list["threshold_value"] = thresholds.pass_mark_pct

    # 4. Excellent Performance (> 90%)
    excellent_list = results_df[
        (results_df["result_status"] == "PASS")
        & (results_df["percentage"] > thresholds.excellent_pct)
    ].copy()
    excellent_list["alert_type"] = "EXCELLENT_PERFORMANCE"
    excellent_list["severity"] = "INFO"
    excellent_list["threshold_value"] = thresholds.excellent_pct

    # 5. Missing Marks
    missing_marks_list = results_df[results_df["result_status"] == "MISSING_MARKS"].copy()
    missing_marks_list["alert_type"] = "MISSING_MARKS"
    missing_marks_list["severity"] = "WARNING"
    missing_marks_list["threshold_value"] = pd.NA

    # 6. Absent Students
    absent_list = results_df[results_df["result_status"] == "ABSENT"].copy()
    absent_list["alert_type"] = "ABSENT_IN_EXAM"
    absent_list["severity"] = "WARNING"
    absent_list["threshold_value"] = pd.NA

    # 7. Performance Decline (semester-over-semester drop >= decline_alert_drop_pct)
    decline_list = sem_comparison_df[
        sem_comparison_df["pct_change"].notna()
        & (sem_comparison_df["pct_change"] <= -thresholds.decline_alert_drop_pct)
    ].copy()
    decline_list["alert_type"] = "PERFORMANCE_DECLINE"
    decline_list["severity"] = "HIGH"
    decline_list["threshold_value"] = -thresholds.decline_alert_drop_pct

    # 8. Subject-wise Warning Report (low class avg or low pass rate)
    subject_warning_report = subject_analytics_df[
        (subject_analytics_df["avg_percentage"] < thresholds.low_subject_avg_pct)
        | (subject_analytics_df["pass_percentage"] < 75.0)
    ].copy()

    # 9. Consolidated Students Requiring Academic Support
    support_reasons: dict[str, set[str]] = {}
    for sid in critical_att["student_id"].unique():
        support_reasons.setdefault(sid, set()).add(
            f"Critical Attendance (<{thresholds.attendance_critical_pct}%)"
        )
    for sid in low_att_only["student_id"].unique():
        support_reasons.setdefault(sid, set()).add(
            f"Low Attendance (<{thresholds.attendance_min_pct}%)"
        )
    for sid in failed_list["student_id"].unique():
        support_reasons.setdefault(sid, set()).add("Subject Failure / Backlog")
    for sid in decline_list["student_id"].unique():
        support_reasons.setdefault(sid, set()).add(
            f"Performance Decline (>={thresholds.decline_alert_drop_pct} pts)"
        )

    stu_meta = results_df[["student_id", "name", "department", "class"]].drop_duplicates("student_id")
    stu_stats = (
        results_df.groupby("student_id", as_index=False)
        .agg(
            overall_avg_pct=("percentage", "mean"),
            overall_avg_attendance=("attendance_pct", "mean"),
            fail_count=("result_status", lambda s: int((s == "FAIL").sum())),
        )
    )
    support_df = stu_meta.merge(stu_stats, on="student_id", how="inner")
    support_df = support_df[support_df["student_id"].isin(support_reasons.keys())].copy()
    support_df["support_reasons"] = support_df["student_id"].map(
        lambda sid: "; ".join(sorted(support_reasons[sid]))
    )
    support_df["risk_factor_count"] = support_df["student_id"].map(lambda sid: len(support_reasons[sid]))
    support_df["overall_avg_pct"] = support_df["overall_avg_pct"].round(2)
    support_df["overall_avg_attendance"] = support_df["overall_avg_attendance"].round(2)
    support_df = support_df.sort_values(
        ["risk_factor_count", "overall_avg_pct"], ascending=[False, True]
    ).reset_index(drop=True)

    # Combined unified alerts log table
    common_cols = [
        "student_id", "name", "department", "semester", "subject_code",
        "alert_type", "severity", "threshold_value",
    ]
    unified_frames = [
        critical_att[common_cols],
        low_att_only[common_cols],
        failed_list[common_cols],
        excellent_list[common_cols],
        missing_marks_list[common_cols],
        absent_list[common_cols],
    ]
    dec_unified = decline_list[["student_id", "name", "department", "semester", "alert_type", "severity", "threshold_value"]].copy()
    dec_unified["subject_code"] = None
    unified_frames.append(dec_unified[common_cols])
    all_alerts = pd.concat(unified_frames, ignore_index=True)

    logger.info(
        "Generated %d total alerts | Shortage: %d | Failed: %d | Decline: %d | Support Students: %d",
        len(all_alerts),
        len(attendance_shortage_list),
        len(failed_list),
        len(decline_list),
        len(support_df),
    )

    return {
        "all_alerts": all_alerts,
        "low_attendance_list": attendance_shortage_list,
        "failed_student_list": failed_list,
        "excellent_student_list": excellent_list,
        "missing_marks_list": missing_marks_list,
        "absent_student_list": absent_list,
        "performance_decline_list": decline_list,
        "subject_warning_report": subject_warning_report,
        "students_requiring_support": support_df,
    }
