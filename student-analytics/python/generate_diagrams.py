"""Generate clean visual ER Diagram and Star Schema PNGs in docs/."""

from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from config import DOCS_DIR, ensure_directories, get_logger

logger = get_logger("generate_diagrams")


def draw_box(ax, x, y, w, h, title, lines, header_color="#1B365D", fill_color="#FFFFFF"):
    box = FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.02",
        linewidth=1.5, edgecolor=header_color, facecolor=fill_color, zorder=2
    )
    ax.add_patch(box)
    hdr_h = 0.055
    hdr = FancyBboxPatch(
        (x, y + h - hdr_h), w, hdr_h, boxstyle="round,pad=0.02,rounding_size=0.02",
        linewidth=1.0, edgecolor=header_color, facecolor=header_color, zorder=3
    )
    ax.add_patch(hdr)
    ax.text(x + w / 2, y + h - hdr_h / 2, title, color="white", fontsize=9.5, fontweight="bold", ha="center", va="center", zorder=4)
    body_text = "\n".join(lines)
    ax.text(x + 0.012, y + h - hdr_h - 0.02, body_text, color="#1C2833", fontsize=7.8, ha="left", va="top", family="monospace", zorder=4)


def draw_connector(ax, x1, y1, x2, y2, label=""):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>", color="#5D6D7E", lw=1.4, shrinkA=2, shrinkB=2),
        zorder=1,
    )
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx, my + 0.012, label, fontsize=7.5, color="#1B365D", ha="center",
                bbox=dict(boxstyle="round,pad=0.15", facecolor="#F4F6F9", edgecolor="none"))


def create_er_diagram_png():
    fig, ax = plt.subplots(figsize=(14, 9))
    ax.set_xlim(0, 1.4)
    ax.set_ylim(0, 1.0)
    ax.axis("off")
    fig.patch.set_facecolor("#F8FAFC")
    ax.text(0.7, 0.96, "Oracle Database Relational ER Diagram", fontsize=15, fontweight="bold", color="#1B365D", ha="center")

    draw_box(ax, 0.04, 0.68, 0.25, 0.20, "DEPARTMENTS", ["PK dept_code", "   dept_name", "   hod_name"])
    draw_box(ax, 0.37, 0.65, 0.28, 0.24, "STUDENTS", ["PK student_id", "   name, email (UQ)", "FK dept_code", "   current_semester", "   class_name, section"])
    draw_box(ax, 0.04, 0.36, 0.25, 0.24, "SUBJECTS", ["PK subject_code", "   subject_name", "FK dept_code", "   semester, credits", "   max_total_marks"])
    draw_box(ax, 0.37, 0.33, 0.29, 0.26, "MARKS", ["PK mark_id", "FK student_id", "FK subject_code", "   semester, exam_status", "   int/ext/asg/prac", "   total_marks, pct"])
    draw_box(ax, 0.37, 0.04, 0.29, 0.22, "ATTENDANCE", ["PK attendance_id", "FK student_id", "FK subject_code", "   semester", "   conducted, attended", "   attendance_pct"])
    draw_box(ax, 0.74, 0.44, 0.30, 0.28, "STUDENT_RESULTS", ["PK result_id", "FK student_id, subject_code", "   semester", "   total_marks, percentage", "   grade_code, grade_points", "   result_status, category"])
    draw_box(ax, 0.74, 0.12, 0.30, 0.23, "ALERTS", ["PK alert_id", "FK student_id, subject_code", "   semester, alert_type", "   severity, metric_value", "   threshold_value"])
    draw_box(ax, 1.11, 0.68, 0.25, 0.20, "GRADE_SCALE", ["PK grade_id", "UQ grade_code", "   min_pct, max_pct", "   grade_points, is_passing"], header_color="#1E8449")
    draw_box(ax, 1.11, 0.40, 0.25, 0.20, "CONFIG_THRESHOLDS", ["PK threshold_key", "   threshold_value", "   unit, description"], header_color="#1E8449")
    draw_box(ax, 1.11, 0.12, 0.25, 0.20, "AUDIT_LOG", ["PK audit_id", "   table_name, op_type", "   record_key, old/new", "   changed_by, changed_at"], header_color="#7D3C98")

    draw_connector(ax, 0.29, 0.78, 0.37, 0.78, "1:N")
    draw_connector(ax, 0.16, 0.68, 0.16, 0.60, "1:N")
    draw_connector(ax, 0.51, 0.65, 0.51, 0.59, "1:N")
    draw_connector(ax, 0.29, 0.46, 0.37, 0.46, "1:N")
    draw_connector(ax, 0.51, 0.33, 0.51, 0.26, "1:N")
    draw_connector(ax, 0.66, 0.50, 0.74, 0.56, "SP_CALC")
    draw_connector(ax, 0.89, 0.44, 0.89, 0.35, "SP_ALERTS")
    draw_connector(ax, 1.11, 0.75, 1.04, 0.62, "Lookup")
    draw_connector(ax, 1.11, 0.48, 1.04, 0.25, "Rules")

    out = DOCS_DIR / "er_diagram.png"
    fig.savefig(out, dpi=160, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved %s", out)


def create_star_schema_png():
    fig, ax = plt.subplots(figsize=(12, 7.5))
    ax.set_xlim(0, 1.2)
    ax.set_ylim(0, 0.9)
    ax.axis("off")
    fig.patch.set_facecolor("#F8FAFC")
    ax.text(0.6, 0.86, "Power BI Star Schema Data Model", fontsize=15, fontweight="bold", color="#1B365D", ha="center")

    draw_box(ax, 0.42, 0.24, 0.36, 0.36, "FACT_ACADEMIC_PERFORMANCE", [
        "PK result_id",
        "FK student_id, dept_code",
        "FK subject_code, semester",
        "   internal/external/asg/prac",
        "   total_marks, max_total_marks",
        "   percentage, grade, grade_points",
        "   result_status, category",
        "   conducted, attended, att_pct",
        "   is_low_att, is_pass, is_outlier",
    ], header_color="#1B365D", fill_color="#EBF5FB")

    draw_box(ax, 0.04, 0.52, 0.28, 0.24, "DIM_STUDENT", ["PK student_id", "   student_name", "   dept_code", "   class_name, section_code"], header_color="#2E86C1")
    draw_box(ax, 0.04, 0.14, 0.28, 0.24, "DIM_DEPARTMENT", ["PK dept_code", "   dept_name", "   hod_name"], header_color="#2E86C1")
    draw_box(ax, 0.88, 0.52, 0.28, 0.26, "DIM_SUBJECT", ["PK subject_code", "   subject_name", "   dept_code, semester", "   credits, max_total_marks"], header_color="#2E86C1")
    draw_box(ax, 0.88, 0.14, 0.28, 0.22, "DIM_SEMESTER", ["PK semester", "   semester_label"], header_color="#2E86C1")

    draw_connector(ax, 0.32, 0.62, 0.42, 0.50, "1 : *")
    draw_connector(ax, 0.32, 0.26, 0.42, 0.34, "1 : *")
    draw_connector(ax, 0.88, 0.62, 0.78, 0.50, "1 : *")
    draw_connector(ax, 0.88, 0.26, 0.78, 0.34, "1 : *")

    out = DOCS_DIR / "star_schema.png"
    fig.savefig(out, dpi=160, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved %s", out)


if __name__ == "__main__":
    ensure_directories()
    create_er_diagram_png()
    create_star_schema_png()
