"""
Phase 3: Oracle Database Loader Module (python-oracledb).

Loads cleaned datasets into Oracle Database using credentials from `.env`,
with transactional batch loading (commit/rollback), exception handling, and
stored procedure invocation (SP_CALCULATE_RESULTS, SP_GENERATE_ALERTS).
Supports `--dry-run` to validate payload preparation without a live DB.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import oracledb
import pandas as pd

from config import DATA_CLEANED_DIR, SQL_DIR, get_logger, get_oracle_config

logger = get_logger("load_to_oracle")


def get_oracle_connection() -> oracledb.Connection:
    """Create an Oracle database connection using `.env` configuration."""
    cfg = get_oracle_config()
    if not cfg["password"]:
        raise ValueError(
            "ORACLE_PASSWORD is not set in .env. Copy .env.example to .env and configure Oracle credentials."
        )
    if cfg["client_dir"]:
        oracledb.init_oracle_client(lib_dir=cfg["client_dir"])

    logger.info("Connecting to Oracle DSN %s as user %s...", cfg["dsn"], cfg["user"])
    return oracledb.connect(user=cfg["user"], password=cfg["password"], dsn=cfg["dsn"])


def execute_sql_script(cursor: oracledb.Cursor, script_path: Path) -> None:
    """Parse and execute SQL statements / PL/SQL blocks separated by `/` or `;`."""
    content = script_path.read_text(encoding="utf-8")
    # Split PL/SQL blocks on standalone `/` lines when present
    if "\n/\n" in content or content.rstrip().endswith("/"):
        blocks = [b.strip() for b in content.split("\n/") if b.strip()]
        for block in blocks:
            if block.upper().startswith("SET SERVEROUTPUT"):
                continue
            cursor.execute(block)
    else:
        for stmt in [s.strip() for s in content.split(";") if s.strip()]:
            if stmt.startswith("--"):
                lines = [ln for ln in stmt.splitlines() if not ln.strip().startswith("--")]
                stmt = "\n".join(lines).strip()
            if stmt:
                cursor.execute(stmt)
    logger.info("Executed SQL script: %s", script_path.name)


def prepare_oracle_batches() -> dict[str, list[tuple[Any, ...]]]:
    """Read cleaned CSVs and convert them into typed tuples for Oracle batch loading."""
    students_df = pd.read_csv(DATA_CLEANED_DIR / "students_cleaned.csv")
    subjects_df = pd.read_csv(DATA_CLEANED_DIR / "subjects_cleaned.csv")
    marks_df = pd.read_csv(DATA_CLEANED_DIR / "marks_cleaned.csv")
    att_df = pd.read_csv(DATA_CLEANED_DIR / "attendance_cleaned.csv")

    def _none_if_na(val: Any) -> Any:
        return None if pd.isna(val) else float(val)

    student_rows = [
        (
            str(r["student_id"]),
            str(r["name"]),
            str(r["department"]),
            int(r["current_semester"]),
            str(r["class"]),
            str(r["section"]),
            str(r["email"]) if pd.notna(r["email"]) else None,
            int(r["admission_year"]),
        )
        for _, r in students_df.iterrows()
    ]

    subject_rows = [
        (
            str(r["subject_code"]),
            str(r["subject_name"]),
            str(r["department"]),
            int(r["semester"]),
            int(r["credits"]),
            float(r["max_internal"]),
            float(r["max_external"]),
            float(r["max_assignment"]),
            float(r["max_practical"]),
            float(r["max_total_marks"]),
        )
        for _, r in subjects_df.iterrows()
    ]

    mark_rows = [
        (
            str(r["student_id"]),
            str(r["subject_code"]),
            int(r["semester"]),
            _none_if_na(r["internal_marks"]),
            _none_if_na(r["external_marks"]),
            _none_if_na(r["assignment_marks"]),
            _none_if_na(r["practical_marks"]),
            float(r["max_total_marks"]),
            str(r["exam_status"]),
            "Y" if bool(r["is_missing_marks"]) else "N",
            _none_if_na(r["total_marks"]),
            _none_if_na(r["percentage"]),
        )
        for _, r in marks_df.iterrows()
    ]

    att_rows = [
        (
            str(r["student_id"]),
            str(r["subject_code"]),
            int(r["semester"]),
            int(r["classes_conducted"]),
            int(r["classes_attended"]),
            float(r["attendance_pct"]),
        )
        for _, r in att_df.iterrows()
    ]

    return {
        "students": student_rows,
        "subjects": subject_rows,
        "marks": mark_rows,
        "attendance": att_rows,
    }


def load_all_to_oracle(init_schema: bool = False, dry_run: bool = False) -> dict[str, Any]:
    """Load cleaned data into Oracle using explicit transactions and error handling."""
    batches = prepare_oracle_batches()
    summary = {k: len(v) for k, v in batches.items()}

    if dry_run:
        logger.info("Dry-run mode: prepared Oracle batches without connecting -> %s", summary)
        return {"status": "DRY_RUN_OK", "batch_counts": summary}

    conn: oracledb.Connection | None = None
    try:
        conn = get_oracle_connection()
        with conn.cursor() as cur:
            if init_schema:
                for fname in (
                    "01_schema.sql",
                    "02_constraints.sql",
                    "03_functions.sql",
                    "04_procedures.sql",
                    "05_triggers.sql",
                    "06_views.sql",
                ):
                    execute_sql_script(cur, SQL_DIR / fname)

            # Clear operational tables cleanly in dependency order for idempotent reload
            for tbl in ("ALERTS", "STUDENT_RESULTS", "ATTENDANCE", "MARKS", "SUBJECTS", "STUDENTS"):
                cur.execute(f"DELETE FROM {tbl}")

            cur.executemany(
                """
                INSERT INTO STUDENTS (
                    student_id, name, dept_code, current_semester,
                    class_name, section_code, email, admission_year
                ) VALUES (:1, :2, :3, :4, :5, :6, :7, :8)
                """,
                batches["students"],
            )

            cur.executemany(
                """
                INSERT INTO SUBJECTS (
                    subject_code, subject_name, dept_code, semester, credits,
                    max_internal, max_external, max_assignment, max_practical, max_total_marks
                ) VALUES (:1, :2, :3, :4, :5, :6, :7, :8, :9, :10)
                """,
                batches["subjects"],
            )

            cur.executemany(
                """
                INSERT INTO MARKS (
                    student_id, subject_code, semester,
                    internal_marks, external_marks, assignment_marks, practical_marks,
                    max_total_marks, exam_status, is_missing_marks, total_marks, percentage
                ) VALUES (:1, :2, :3, :4, :5, :6, :7, :8, :9, :10, :11, :12)
                """,
                batches["marks"],
            )

            cur.executemany(
                """
                INSERT INTO ATTENDANCE (
                    student_id, subject_code, semester,
                    classes_conducted, classes_attended, attendance_pct
                ) VALUES (:1, :2, :3, :4, :5, :6)
                """,
                batches["attendance"],
            )

            # Commit loaded base tables before invoking PL/SQL calculation procedures
            conn.commit()
            logger.info("Committed Oracle base tables: %s", summary)

            cur.callproc("SP_CALCULATE_RESULTS", [None])
            cur.callproc("SP_GENERATE_ALERTS", [None])
            conn.commit()
            logger.info("Executed SP_CALCULATE_RESULTS and SP_GENERATE_ALERTS successfully.")

        return {"status": "ORACLE_LOAD_OK", "batch_counts": summary}

    except Exception as exc:
        if conn is not None:
            conn.rollback()
            logger.error("Transaction rolled back due to error: %s", exc)
        raise
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load cleaned academic data into Oracle DB.")
    parser.add_argument("--init-schema", action="store_true", help="Run SQL DDL/PL-SQL setup scripts first.")
    parser.add_argument("--dry-run", action="store_true", help="Validate batches without connecting to Oracle.")
    args = parser.parse_args()
    load_all_to_oracle(init_schema=args.init_schema, dry_run=args.dry_run)
