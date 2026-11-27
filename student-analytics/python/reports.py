"""
Phase 3: Reports & Visualization Module.

Generates:
- Downloadable CSV + Excel (.xlsx) reports in reports/:
  1. Student-wise Result Report
  2. Department-wise Report
  3. Attendance Shortage Report
  4. Topper Report (Top 10 Overall, Dept Toppers, Subject Toppers)
  5. Failed-Student Report
  6. Grade Distribution Report
  7. Data-Quality Report
  8. Semester Comparison Report
  9. Alerts & Academic Support Report
- Executive Summary PDF Report (reports/executive_analytics_report.pdf)
- Matplotlib/Seaborn charts saved to reports/ and docs/screenshots/
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from fpdf import FPDF, XPos, YPos

from alerts import generate_alerts
from analytics import compute_all_analytics
from clean_transform import run_clean_transform
from config import REPORTS_DIR, SCREENSHOTS_DIR, THRESHOLDS, ensure_directories, get_logger

logger = get_logger("reports")

sns.set_theme(style="whitegrid", palette="deep")
PALETTE_PRIMARY = ["#1B365D", "#2E6B9E", "#4FA3D1", "#E68A00", "#C0392B"]


def save_csv_and_excel(name: str, sheets: dict[str, pd.DataFrame]) -> None:
    """Save primary sheet to CSV and all sheets to a formatted Excel workbook."""
    first_key = next(iter(sheets))
    sheets[first_key].to_csv(REPORTS_DIR / f"{name}.csv", index=False)

    xlsx_path = REPORTS_DIR / f"{name}.xlsx"
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            safe_sheet = sheet_name[:31]
            df.to_excel(writer, sheet_name=safe_sheet, index=False)
            ws = writer.sheets[safe_sheet]
            for col_cells in ws.columns:
                max_len = max((len(str(c.value or "")) for c in col_cells), default=10)
                ws.column_dimensions[col_cells[0].column_letter].width = min(max_len + 3, 42)


def generate_charts(
    results_df: pd.DataFrame,
    analytics_data: dict[str, pd.DataFrame],
    alerts_data: dict[str, pd.DataFrame],
) -> list[Path]:
    """Create 6 publication-quality Matplotlib/Seaborn charts in reports/ & docs/screenshots/."""
    chart_paths: list[Path] = []

    # 1. Department Performance (Avg % & Pass %)
    dept_df = analytics_data["department_summary"].sort_values("avg_percentage", ascending=False)
    fig, ax1 = plt.subplots(figsize=(9, 5))
    bars = ax1.bar(dept_df["department"], dept_df["avg_percentage"], color="#1B365D", width=0.5, label="Avg Marks (%)")
    ax1.set_ylabel("Average Marks (%)", color="#1B365D", fontweight="bold")
    ax1.set_ylim(0, 105)
    ax1.set_title("Department-Wise Academic Performance & Pass Rate", fontsize=13, fontweight="bold", pad=12)
    for bar in bars:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.1f}%", ha="center", va="bottom", fontsize=9)
    ax2 = ax1.twinx()
    ax2.plot(dept_df["department"], dept_df["pass_percentage"], color="#E68A00", marker="o", linewidth=2.5, label="Pass Rate (%)")
    ax2.set_ylabel("Pass Rate (%)", color="#E68A00", fontweight="bold")
    ax2.set_ylim(0, 105)
    fig.tight_layout()
    p1 = REPORTS_DIR / "chart_01_department_performance.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    chart_paths.append(p1)

    # 2. Grade Distribution
    grade_order = ["O", "A+", "A", "B+", "B", "C", "F", "AB", "INC"]
    grade_counts = results_df["grade"].value_counts().reindex(grade_order, fill_value=0)
    fig, ax = plt.subplots(figsize=(9, 5))
    colors = ["#1E8449", "#27AE60", "#2E86C1", "#5DADE2", "#F39C12", "#E67E22", "#C0392B", "#7F8C8D", "#8E44AD"]
    bars = ax.bar(grade_counts.index, grade_counts.values, color=colors)
    ax.set_title("Overall Grade Distribution Across All Evaluations", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Grade")
    ax.set_ylabel("Student-Subject Evaluations")
    for bar in bars:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + max(grade_counts.values) * 0.015, f"{int(h)}", ha="center", fontsize=9)
    fig.tight_layout()
    p2 = REPORTS_DIR / "chart_02_grade_distribution.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    chart_paths.append(p2)

    # 3. Attendance Band vs Average Marks
    att_bands = analytics_data["attendance_bands"]
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(12, 5))
    sns.barplot(data=att_bands, x="attendance_band", y="avg_marks_pct", hue="attendance_band",
                palette=["#1E8449", "#2E86C1", "#C0392B"], legend=False, ax=ax_l)
    ax_l.set_title("Average Marks (%) by Attendance Band", fontweight="bold")
    ax_l.set_xlabel("Attendance Band")
    ax_l.set_ylabel("Average Marks (%)")
    ax_l.set_ylim(0, 100)
    for p in ax_l.patches:
        h = p.get_height()
        ax_l.text(p.get_x() + p.get_width() / 2, h + 1.5, f"{h:.1f}%", ha="center", fontsize=9)

    sample = results_df[results_df["percentage"].notna() & (results_df["classes_conducted"] > 0)].sample(
        n=min(1500, len(results_df)), random_state=42
    )
    sns.regplot(data=sample, x="attendance_pct", y="percentage",
                scatter_kws={"alpha": 0.25, "s": 14, "color": "#2E6B9E"},
                line_kws={"color": "#C0392B", "linewidth": 2}, ax=ax_r)
    ax_r.axvline(THRESHOLDS.attendance_min_pct, color="#E67E22", linestyle="--", label=f"Min Threshold ({THRESHOLDS.attendance_min_pct}%)")
    ax_r.set_title("Attendance % vs Marks % Correlation", fontweight="bold")
    ax_r.set_xlabel("Attendance (%)")
    ax_r.set_ylabel("Marks (%)")
    ax_r.legend()
    fig.tight_layout()
    p3 = REPORTS_DIR / "chart_03_attendance_vs_marks.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    chart_paths.append(p3)

    # 4. Semester-over-Semester Trend
    sem_trend = analytics_data["overall_semester_trend"]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(sem_trend["semester"], sem_trend["avg_percentage"], marker="o", linewidth=2.5, color="#1B365D", label="Avg Marks (%)")
    ax.plot(sem_trend["semester"], sem_trend["avg_attendance_pct"], marker="s", linewidth=2.5, color="#1E8449", label="Avg Attendance (%)")
    ax.plot(sem_trend["semester"], sem_trend["pass_percentage"], marker="^", linewidth=2.0, linestyle="--", color="#E68A00", label="Pass Rate (%)")
    ax.set_title("Semester-Over-Semester Academic & Attendance Trends", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Semester")
    ax.set_ylabel("Percentage (%)")
    ax.set_xticks(sem_trend["semester"])
    ax.set_ylim(40, 100)
    ax.legend()
    fig.tight_layout()
    p4 = REPORTS_DIR / "chart_04_semester_trend.png"
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    chart_paths.append(p4)

    # 5. Top 12 Most Difficult Subjects (Lowest Avg %)
    hard_subs = analytics_data["subject_analytics"].head(12).copy()
    hard_subs["label"] = hard_subs["subject_code"] + " - " + hard_subs["subject_name"].str.slice(0, 22)
    fig, ax = plt.subplots(figsize=(10, 6))
    sns.barplot(data=hard_subs, y="label", x="avg_percentage", hue="difficulty_rating", dodge=False,
                palette={"HIGH_DIFFICULTY": "#C0392B", "MODERATE_DIFFICULTY": "#E67E22", "NORMAL": "#2E86C1"}, ax=ax)
    ax.axvline(THRESHOLDS.low_subject_avg_pct, color="#7F8C8D", linestyle="--", label=f"Difficulty Cutoff ({THRESHOLDS.low_subject_avg_pct}%)")
    ax.set_title("Subject Difficulty Analysis (Lowest Class Averages)", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Average Marks (%)")
    ax.set_ylabel("Subject")
    ax.legend(loc="lower right")
    fig.tight_layout()
    p5 = REPORTS_DIR / "chart_05_subject_difficulty.png"
    fig.savefig(p5, dpi=150)
    plt.close(fig)
    chart_paths.append(p5)

    # 6. Alerts Breakdown
    all_alerts = alerts_data["all_alerts"]
    alert_counts = all_alerts.groupby(["alert_type", "severity"], as_index=False).size().sort_values("size", ascending=True)
    fig, ax = plt.subplots(figsize=(9, 5))
    sev_palette = {"CRITICAL": "#C0392B", "HIGH": "#E67E22", "WARNING": "#F1C40F", "INFO": "#2E86C1"}
    bar_colors = [sev_palette.get(s, "#7F8C8D") for s in alert_counts["severity"]]
    bars = ax.barh(alert_counts["alert_type"], alert_counts["size"], color=bar_colors)
    ax.set_title("Automated Academic & Attendance Alerts Breakdown", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Number of Alerts")
    for bar in bars:
        w = bar.get_width()
        ax.text(w + max(alert_counts["size"]) * 0.01, bar.get_y() + bar.get_height() / 2, f"{int(w)}", va="center", fontsize=9)
    fig.tight_layout()
    p6 = REPORTS_DIR / "chart_06_alerts_breakdown.png"
    fig.savefig(p6, dpi=150)
    plt.close(fig)
    chart_paths.append(p6)

    # Copy charts into docs/screenshots/ for README embedding
    for p in chart_paths:
        shutil.copy2(p, SCREENSHOTS_DIR / p.name)

    logger.info("Saved %d charts to %s and %s", len(chart_paths), REPORTS_DIR, SCREENSHOTS_DIR)
    return chart_paths


def generate_pdf_summary(
    analytics_data: dict[str, pd.DataFrame],
    alerts_data: dict[str, pd.DataFrame],
    dq_report: dict[str, Any],
    chart_paths: list[Path],
) -> Path:
    """Create an executive summary PDF report in reports/executive_analytics_report.pdf."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Student Academic Performance Analytics Report", new_x=XPos.LMARGIN, new_y=YPos.NEXT, align="C")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        7,
        f"Total Students: {len(analytics_data['student_summary'])} | "
        f"Evaluations: {dq_report.get('final_cleaned_records', 0)} | "
        f"Manual Grade Verification: {dq_report.get('manual_verification_passed', 0)}/{dq_report.get('manual_verification_total', 0)} Passed",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
        align="C",
    )
    pdf.ln(5)

    # Department Summary Table
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "1. Department Performance Summary", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "B", 9)
    headers = ["Dept", "Students", "Evals", "Avg %", "Pass %", "Avg Att %", "Low Att"]
    widths = [20, 22, 22, 24, 24, 28, 25]
    for h, w in zip(headers, widths):
        pdf.cell(w, 7, h, border=1, align="C")
    pdf.ln()

    pdf.set_font("Helvetica", "", 9)
    for _, r in analytics_data["department_summary"].iterrows():
        vals = [
            str(r["department"]),
            str(int(r["total_students"])),
            str(int(r["total_evaluations"])),
            f"{r['avg_percentage']:.2f}",
            f"{r['pass_percentage']:.2f}",
            f"{r['avg_attendance_pct']:.2f}",
            str(int(r["low_attendance_records"])),
        ]
        for v, w in zip(vals, widths):
            pdf.cell(w, 6, v, border=1, align="C")
        pdf.ln()

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "2. Data Quality & Alerts Highlights", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    highlights = [
        f"- Raw records received: {dq_report.get('total_records_received')} | Valid: {dq_report.get('valid_records')} | Invalid detected: {dq_report.get('invalid_records')}",
        f"- Duplicate record keys dropped: {dq_report.get('dropped_duplicates')} | Missing student IDs dropped: {dq_report.get('dropped_missing_student_id_records')}",
        f"- Range-corrected records: {dq_report.get('corrected_records')}",
        f"- Low/Critical attendance alerts (<{THRESHOLDS.attendance_min_pct}%): {len(alerts_data['low_attendance_list'])}",
        f"- Failed subject records: {len(alerts_data['failed_student_list'])} | Students needing academic support: {len(alerts_data['students_requiring_support'])}",
    ]
    for line in highlights:
        pdf.cell(0, 6, line, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Embed first 2 charts cleanly
    for cp in chart_paths[:2]:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8, cp.stem.replace("_", " ").title(), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.image(str(cp), x=12, w=185)

    out_path = REPORTS_DIR / "executive_analytics_report.pdf"
    pdf.output(str(out_path))
    logger.info("Generated PDF report: %s", out_path)
    return out_path


def generate_all_reports() -> dict[str, Any]:
    """Run the full Phase 3 pipeline: clean, analyze, alert, export CSV/Excel/PDF + charts."""
    ensure_directories()
    results_df, outliers_df, dq_report = run_clean_transform()
    analytics_data = compute_all_analytics(results_df)
    alerts_data = generate_alerts(
        results_df,
        analytics_data["student_semester_comparison"],
        analytics_data["subject_analytics"],
    )

    # 1. Student-wise result report
    save_csv_and_excel(
        "student_result_report",
        {
            "Student_Overall_Summary": analytics_data["student_summary"],
            "Subject_Level_Results": results_df.head(5000),
        },
    )
    # Full subject-level CSV for complete export
    results_df.to_csv(REPORTS_DIR / "student_subject_results_full.csv", index=False)

    # 2. Department-wise report
    save_csv_and_excel(
        "department_report",
        {
            "Department_Summary": analytics_data["department_summary"],
            "Class_Summary": analytics_data["class_summary"],
            "Subject_Analytics": analytics_data["subject_analytics"],
        },
    )

    # 3. Attendance shortage report
    save_csv_and_excel(
        "attendance_shortage_report",
        {
            "Attendance_Shortage": alerts_data["low_attendance_list"],
            "Attendance_Bands": analytics_data["attendance_bands"],
        },
    )

    # 4. Topper report
    save_csv_and_excel(
        "topper_report",
        {
            "Top_10_Overall": analytics_data["top_10_overall"],
            "Department_Toppers": analytics_data["department_toppers"],
            "Subject_Toppers": analytics_data["subject_toppers"],
            "Lowest_Performers": analytics_data["lowest_performers"],
        },
    )

    # 5. Failed-student report
    save_csv_and_excel(
        "failed_student_report",
        {
            "Failed_Subject_Records": alerts_data["failed_student_list"],
            "Backlog_Students": analytics_data["backlog_students"],
        },
    )

    # 6. Grade distribution report
    save_csv_and_excel(
        "grade_distribution_report",
        {
            "Grade_Distribution": analytics_data["grade_distribution"],
            "Performance_Categories": analytics_data["performance_category_dist"],
        },
    )

    # 7. Data-quality report (Excel supplement to CSV/JSON)
    dq_df = pd.read_csv(REPORTS_DIR / "data_quality_report.csv")
    man_df = pd.read_csv(REPORTS_DIR / "manual_grade_verification_results.csv")
    save_csv_and_excel(
        "data_quality_report",
        {
            "Data_Quality_Summary": dq_df,
            "Manual_Grade_Verification": man_df,
            "Detected_Outliers": outliers_df,
        },
    )

    # 8. Semester comparison report
    save_csv_and_excel(
        "semester_comparison_report",
        {
            "Overall_Semester_Trend": analytics_data["overall_semester_trend"],
            "Student_Sem_Comparison": analytics_data["student_semester_comparison"],
        },
    )

    # 9. Alerts & Academic Support report
    save_csv_and_excel(
        "alerts_and_support_report",
        {
            "Students_Requiring_Support": alerts_data["students_requiring_support"],
            "Subject_Warnings": alerts_data["subject_warning_report"],
            "Performance_Decline": alerts_data["performance_decline_list"],
            "Excellent_Performers": alerts_data["excellent_student_list"],
            "Missing_Marks": alerts_data["missing_marks_list"],
            "Absent_Students": alerts_data["absent_student_list"],
        },
    )

    chart_paths = generate_charts(results_df, analytics_data, alerts_data)
    pdf_path = generate_pdf_summary(analytics_data, alerts_data, dq_report, chart_paths)

    logger.info("Phase 3 reporting complete. All CSV, Excel, PDF, and PNG outputs written to %s", REPORTS_DIR)
    return {
        "dq_report": dq_report,
        "analytics": analytics_data,
        "alerts": alerts_data,
        "charts": chart_paths,
        "pdf": pdf_path,
    }


if __name__ == "__main__":
    generate_all_reports()
