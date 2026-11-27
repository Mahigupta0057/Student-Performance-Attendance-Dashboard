"""
Central configuration module for the Student Academic Performance Analytics System.

Note: Institutional rules take priority over default thresholds configured here
or in the Oracle CONFIG_THRESHOLDS / GRADE_SCALE tables. Override via `.env` or
database configuration tables without modifying code.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

# Resolve project root paths
PYTHON_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PYTHON_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_RAW_DIR = DATA_DIR / "raw"
DATA_CLEANED_DIR = DATA_DIR / "cleaned"
SQL_DIR = PROJECT_ROOT / "sql"
REPORTS_DIR = PROJECT_ROOT / "reports"
DOCS_DIR = PROJECT_ROOT / "docs"
SCREENSHOTS_DIR = DOCS_DIR / "screenshots"
POWERBI_DIR = PROJECT_ROOT / "powerbi"
TESTS_DIR = PROJECT_ROOT / "tests"

# Load environment variables from .env if present
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class ThresholdConfig:
    """Configurable academic, attendance, and alerting thresholds.

    Institutional rules take priority over these defaults.
    """

    attendance_min_pct: float = float(os.getenv("ATTENDANCE_MIN_PCT", "75.0"))
    attendance_critical_pct: float = float(os.getenv("ATTENDANCE_CRITICAL_PCT", "60.0"))
    attendance_high_band_pct: float = float(os.getenv("ATTENDANCE_HIGH_BAND_PCT", "90.0"))
    pass_mark_pct: float = float(os.getenv("PASS_MARK_PCT", "40.0"))
    excellent_pct: float = float(os.getenv("EXCELLENT_PCT", "90.0"))
    perf_excellent_min: float = float(os.getenv("PERF_EXCELLENT_MIN", "85.0"))
    perf_good_min: float = float(os.getenv("PERF_GOOD_MIN", "70.0"))
    perf_average_min: float = float(os.getenv("PERF_AVERAGE_MIN", "50.0"))
    decline_alert_drop_pct: float = float(os.getenv("DECLINE_ALERT_DROP_PCT", "10.0"))
    low_subject_avg_pct: float = float(os.getenv("LOW_SUBJECT_AVG_PCT", "55.0"))


@dataclass(frozen=True)
class GradeBand:
    """Single grade scale band."""

    grade: str
    min_pct: float
    max_pct: float
    grade_points: float
    description: str
    is_passing: bool


# Default Grade Scale (mirrored in Oracle GRADE_SCALE table; institutional rules override)
DEFAULT_GRADE_SCALE: tuple[GradeBand, ...] = (
    GradeBand("O", 90.0, 100.0, 10.0, "Outstanding", True),
    GradeBand("A+", 80.0, 89.9999, 9.0, "Excellent", True),
    GradeBand("A", 70.0, 79.9999, 8.0, "Very Good", True),
    GradeBand("B+", 60.0, 69.9999, 7.0, "Good", True),
    GradeBand("B", 50.0, 59.9999, 6.0, "Above Average", True),
    GradeBand("C", 40.0, 49.9999, 5.0, "Average / Pass", True),
    GradeBand("F", 0.0, 39.9999, 0.0, "Fail", False),
)

THRESHOLDS = ThresholdConfig()
RANDOM_SEED = int(os.getenv("RANDOM_SEED", "42"))
NUM_STUDENTS = int(os.getenv("NUM_STUDENTS", "550"))

DEPARTMENTS: dict[str, str] = {
    "CSE": "Computer Science & Engineering",
    "ECE": "Electronics & Communication Engineering",
    "ME": "Mechanical Engineering",
    "CE": "Civil Engineering",
    "IT": "Information Technology",
}


def get_oracle_config() -> dict[str, str]:
    """Return Oracle connection parameters loaded from environment variables."""
    return {
        "user": os.getenv("ORACLE_USER", "student_analytics"),
        "password": os.getenv("ORACLE_PASSWORD", ""),
        "dsn": os.getenv("ORACLE_DSN", "localhost:1521/XEPDB1"),
        "client_dir": os.getenv("ORACLE_CLIENT_DIR", ""),
    }


def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """Create or return a formatted logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger


def ensure_directories() -> None:
    """Ensure all required project output directories exist."""
    for directory in (
        DATA_RAW_DIR,
        DATA_CLEANED_DIR,
        REPORTS_DIR,
        DOCS_DIR,
        SCREENSHOTS_DIR,
        POWERBI_DIR,
        SQL_DIR,
        TESTS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def compute_attendance_pct(
    classes_attended: float | int | None,
    classes_conducted: float | int | None,
) -> float:
    """Calculate attendance percentage safely, avoiding division by zero.

    Returns 0.0 if classes_conducted is 0 or null.
    """
    if classes_conducted is None or classes_attended is None:
        return 0.0
    try:
        conducted = float(classes_conducted)
        attended = float(classes_attended)
    except (TypeError, ValueError):
        return 0.0
    if conducted <= 0.0 or attended < 0.0:
        return 0.0
    return round((attended / conducted) * 100.0, 2)


def map_grade(
    percentage: float | None,
    exam_status: str = "Present",
    has_missing_marks: bool = False,
    thresholds: ThresholdConfig = THRESHOLDS,
    grade_scale: tuple[GradeBand, ...] = DEFAULT_GRADE_SCALE,
) -> dict[str, Any]:
    """Map percentage, exam status, and completeness to grade, result status, and grade points.

    Institutional rules take priority over default grade boundaries.
    """
    status_norm = str(exam_status).strip().title() if exam_status is not None else "Present"

    if status_norm == "Absent":
        return {
            "grade": "AB",
            "result_status": "ABSENT",
            "grade_points": 0.0,
            "is_pass": False,
        }

    if has_missing_marks or percentage is None:
        return {
            "grade": "INC",
            "result_status": "MISSING_MARKS",
            "grade_points": 0.0,
            "is_pass": False,
        }

    pct = round(float(percentage), 2)

    if pct < thresholds.pass_mark_pct:
        return {
            "grade": "F",
            "result_status": "FAIL",
            "grade_points": 0.0,
            "is_pass": False,
        }

    # Evaluate bands from highest min_pct to lowest
    for band in sorted(grade_scale, key=lambda b: b.min_pct, reverse=True):
        if pct >= band.min_pct:
            return {
                "grade": band.grade,
                "result_status": "PASS" if band.is_passing else "FAIL",
                "grade_points": band.grade_points,
                "is_pass": band.is_passing,
            }

    return {
        "grade": "F",
        "result_status": "FAIL",
        "grade_points": 0.0,
        "is_pass": False,
    }


def categorize_performance(
    percentage: float | None,
    thresholds: ThresholdConfig = THRESHOLDS,
) -> str:
    """Categorize academic performance into Excellent, Good, Average, or Poor."""
    if percentage is None:
        return "Poor"
    pct = float(percentage)
    if pct >= thresholds.perf_excellent_min:
        return "Excellent"
    if pct >= thresholds.perf_good_min:
        return "Good"
    if pct >= thresholds.perf_average_min:
        return "Average"
    return "Poor"
