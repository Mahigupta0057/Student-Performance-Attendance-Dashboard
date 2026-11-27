"""
Phase 1: Seeded, reproducible synthetic data generator.

Generates realistic multi-semester academic & attendance data for 550+ students
across 5 departments, 6 semesters, 6-8 subjects per semester, and classes/sections,
along with deliberate dirty data injections and 25 manually verifiable edge-case
students in data/manual_verification.csv.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from config import (
    DATA_DIR,
    DATA_RAW_DIR,
    DEPARTMENTS,
    NUM_STUDENTS,
    RANDOM_SEED,
    THRESHOLDS,
    compute_attendance_pct,
    ensure_directories,
    get_logger,
    map_grade,
)

logger = get_logger("generate_data")

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Shaurya", "Atharv", "Pranav", "Rohan", "Kabir", "Nikhil",
    "Ananya", "Diya", "Aadhya", "Saanvi", "Pari", "Myra", "Aarohi", "Ira",
    "Kavya", "Meera", "Neha", "Pooja", "Riya", "Shreya", "Tanvi", "Zoya",
    "Siddharth", "Varun", "Karan", "Rahul", "Sneha", "Nandini", "Harsh", "Dev",
]

LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Gupta", "Singh",
    "Kumar", "Joshi", "Mehta", "Desai", "Kulkarni", "Rao", "Das", "Choudhary",
    "Agarwal", "Banerjee", "Menon", "Mishra", "Pillai", "Bhat", "Saxena", "Tiwari",
]

SUBJECT_TEMPLATES: dict[str, dict[int, list[tuple[str, int, int]]]] = {
    "CSE": {
        1: [("Programming in C", 4, 100), ("Discrete Mathematics", 4, 100), ("Digital Logic Design", 3, 100),
            ("Engineering Physics", 3, 100), ("Communication Skills", 2, 100), ("Engineering Graphics", 2, 100)],
        2: [("Data Structures", 4, 100), ("Object Oriented Programming", 4, 100), ("Linear Algebra", 4, 100),
            ("Computer Organization", 3, 100), ("Environmental Science", 2, 100), ("Python Workshop", 2, 100)],
        3: [("Design & Analysis of Algorithms", 4, 100), ("Database Management Systems", 4, 100),
            ("Operating Systems", 4, 100), ("Probability & Statistics", 3, 100), ("Software Engineering", 3, 100),
            ("Web Technologies", 3, 100), ("DBMS Lab", 2, 100)],
        4: [("Computer Networks", 4, 100), ("Theory of Computation", 4, 100), ("Microprocessors", 3, 100),
            ("Java Enterprise Systems", 3, 100), ("Data Warehousing", 3, 100), ("UI/UX Engineering", 2, 100),
            ("OS & Networks Lab", 2, 100)],
        5: [("Machine Learning", 4, 100), ("Compiler Design", 4, 100), ("Cloud Computing", 3, 100),
            ("Distributed Systems", 3, 100), ("Information Security", 3, 100), ("Big Data Analytics", 3, 100),
            ("DevOps Practice", 2, 100), ("ML Mini Project", 3, 150)],
        6: [("Deep Learning", 4, 100), ("Natural Language Processing", 3, 100), ("Data Engineering", 4, 100),
            ("Blockchain Architecture", 3, 100), ("Edge Computing", 3, 100), ("Cloud Security", 3, 100),
            ("Technical Seminar", 2, 100), ("Capstone Project I", 4, 150)],
    },
    "ECE": {
        1: [("Basic Electronics", 4, 100), ("Engineering Calculus", 4, 100), ("Physics of Materials", 3, 100),
            ("C Programming", 3, 100), ("Engineering Drawing", 2, 100), ("Professional Ethics", 2, 100)],
        2: [("Network Theory", 4, 100), ("Analog Electronic Circuits", 4, 100), ("Differential Equations", 4, 100),
            ("Digital Electronics", 3, 100), ("Signals & Systems", 3, 100), ("Electronics Lab I", 2, 100)],
        3: [("Microcontrollers", 4, 100), ("Electromagnetic Fields", 4, 100), ("Linear Integrated Circuits", 3, 100),
            ("Analog Communication", 4, 100), ("Control Systems", 3, 100), ("Instrumentation", 2, 100),
            ("Communication Lab", 2, 100)],
        4: [("Digital Signal Processing", 4, 100), ("Digital Communication", 4, 100), ("VLSI Design", 4, 100),
            ("Antenna & Wave Propagation", 3, 100), ("Embedded C Systems", 3, 100), ("CMOS Circuits", 3, 100),
            ("DSP Lab", 2, 100)],
        5: [("Wireless Communication", 4, 100), ("Optical Fiber Systems", 3, 100), ("IoT Architectures", 4, 100),
            ("RF Circuit Design", 3, 100), ("FPGA Prototyping", 3, 100), ("Image Processing", 3, 100),
            ("Robotics Sensors", 2, 100), ("Embedded Project", 3, 150)],
        6: [("5G & Satellite Networks", 4, 100), ("Low Power VLSI", 4, 100), ("Radar Systems", 3, 100),
            ("Biomedical Signal Processing", 3, 100), ("Hardware Security", 3, 100), ("MEMS Technology", 3, 100),
            ("Industry Seminar", 2, 100), ("Capstone Design I", 4, 150)],
    },
    "ME": {
        1: [("Engineering Mechanics", 4, 100), ("Engineering Mathematics I", 4, 100), ("Engineering Chemistry", 3, 100),
            ("Workshop Practice", 3, 100), ("Computer Aided Drafting", 3, 100), ("Communication Skills", 2, 100)],
        2: [("Strength of Materials", 4, 100), ("Engineering Thermodynamics", 4, 100), ("Mathematics II", 4, 100),
            ("Material Science", 3, 100), ("Manufacturing Processes", 3, 100), ("Materials Testing Lab", 2, 100)],
        3: [("Fluid Mechanics", 4, 100), ("Kinematics of Machinery", 4, 100), ("Applied Thermodynamics", 4, 100),
            ("Metallurgy", 3, 100), ("Machine Drawing", 3, 100), ("Numerical Methods", 3, 100),
            ("Fluid Lab", 2, 100)],
        4: [("Heat & Mass Transfer", 4, 100), ("Dynamics of Machinery", 4, 100), ("Design of Machine Elements", 4, 100),
            ("Metrology & Quality", 3, 100), ("CAD/CAM Systems", 3, 100), ("Industrial Engineering", 3, 100),
            ("Thermal Lab", 2, 100)],
        5: [("Finite Element Analysis", 4, 100), ("Internal Combustion Engines", 3, 100), ("Mechatronics", 4, 100),
            ("Refrigeration & HVAC", 3, 100), ("Operations Research", 3, 100), ("Robotics & Automation", 3, 100),
            ("Additive Manufacturing", 2, 100), ("Design Mini Project", 3, 150)],
        6: [("Computational Fluid Dynamics", 4, 100), ("Automobile Engineering", 3, 100), ("Composite Materials", 3, 100),
            ("Power Plant Engineering", 3, 100), ("Supply Chain Analytics", 3, 100), ("Tribology", 3, 100),
            ("Technical Seminar", 2, 100), ("Capstone Fabrication", 4, 150)],
    },
    "CE": {
        1: [("Engineering Statics", 4, 100), ("Calculus & Geometry", 4, 100), ("Building Materials", 3, 100),
            ("Surveying I", 3, 100), ("Engineering Geology", 3, 100), ("Technical Writing", 2, 100)],
        2: [("Mechanics of Solids", 4, 100), ("Fluid Statics & Flow", 4, 100), ("Surveying II", 4, 100),
            ("Concrete Technology", 3, 100), ("Building Construction", 3, 100), ("Surveying Field Lab", 2, 100)],
        3: [("Structural Analysis I", 4, 100), ("Geotechnical Engineering I", 4, 100), ("Hydraulics", 4, 100),
            ("Transportation Engg I", 3, 100), ("Environmental Engg I", 3, 100), ("Estimation & Costing", 3, 100),
            ("Concrete Testing Lab", 2, 100)],
        4: [("Structural Analysis II", 4, 100), ("Reinforced Concrete Design", 4, 100), ("Geotechnical Engg II", 4, 100),
            ("Hydrology & Irrigation", 3, 100), ("Environmental Engg II", 3, 100), ("GIS & Remote Sensing", 3, 100),
            ("Geotech Lab", 2, 100)],
        5: [("Steel Structure Design", 4, 100), ("Foundation Engineering", 4, 100), ("Highway & Pavement", 3, 100),
            ("Construction Management", 3, 100), ("Prestressed Concrete", 3, 100), ("Urban Planning", 3, 100),
            ("BIM Modeling", 2, 100), ("Structural Mini Project", 3, 150)],
        6: [("Earthquake Resistant Design", 4, 100), ("Bridge Engineering", 3, 100), ("Smart Cities Infra", 3, 100),
            ("Traffic Engineering", 3, 100), ("Sustainable Construction", 3, 100), ("Contract & Arbitration", 3, 100),
            ("Site Seminar", 2, 100), ("Capstone Design", 4, 150)],
    },
    "IT": {
        1: [("Foundations of Computing", 4, 100), ("Discrete Structures", 4, 100), ("Digital Systems", 3, 100),
            ("Applied Physics", 3, 100), ("Business Communication", 2, 100), ("Linux Fundamentals", 2, 100)],
        2: [("Data Structures & Algo", 4, 100), ("Object Oriented Systems", 4, 100), ("Applied Statistics", 4, 100),
            ("System Architecture", 3, 100), ("Green Computing", 2, 100), ("Scripting Lab", 2, 100)],
        3: [("Database Systems", 4, 100), ("Operating Systems", 4, 100), ("Frontend Engineering", 3, 100),
            ("Software Design Patterns", 3, 100), ("Discrete Optimization", 3, 100), ("REST API Engineering", 3, 100),
            ("Full Stack Lab", 2, 100)],
        4: [("Enterprise Networking", 4, 100), ("Cloud Native Apps", 4, 100), ("Data Mining", 3, 100),
            ("Mobile App Development", 3, 100), ("Cybersecurity Basics", 3, 100), ("Agile & Testing", 3, 100),
            ("Cloud Lab", 2, 100)],
        5: [("Applied Machine Learning", 4, 100), ("Enterprise Data Pipelines", 4, 100), ("Kubernetes & SRE", 3, 100),
            ("Network Defense", 3, 100), ("Business Intelligence", 3, 100), ("Recommender Systems", 3, 100),
            ("API Security", 2, 100), ("Data Engineering Project", 3, 150)],
        6: [("Generative AI Systems", 4, 100), ("Streaming Analytics", 4, 100), ("Zero Trust Security", 3, 100),
            ("MLOps & Monitoring", 3, 100), ("Product Analytics", 3, 100), ("Enterprise ERP", 3, 100),
            ("Tech Seminar", 2, 100), ("Capstone Project", 4, 150)],
    },
}


def build_subjects_catalog() -> pd.DataFrame:
    """Create the master subject allocation table across all 5 departments and 6 semesters."""
    rows: list[dict[str, Any]] = []
    for dept_code, sem_map in SUBJECT_TEMPLATES.items():
        for semester, subjects in sem_map.items():
            for idx, (sub_name, credits, max_total) in enumerate(subjects, start=1):
                sub_code = f"{dept_code}{semester}{idx:02d}"
                if max_total == 150:
                    max_internal, max_external, max_assignment, max_practical = 30, 70, 20, 30
                else:
                    max_internal, max_external, max_assignment, max_practical = 20, 50, 10, 20
                rows.append(
                    {
                        "subject_code": sub_code,
                        "subject_name": sub_name,
                        "department": dept_code,
                        "semester": semester,
                        "credits": credits,
                        "max_internal": max_internal,
                        "max_external": max_external,
                        "max_assignment": max_assignment,
                        "max_practical": max_practical,
                        "max_total_marks": max_total,
                    }
                )
    return pd.DataFrame(rows)


def generate_students(rng: np.random.Generator, num_students: int) -> pd.DataFrame:
    """Generate 550 synthetic student profiles across 5 departments and 3 sections."""
    dept_codes = list(DEPARTMENTS.keys())
    sections = ["A", "B", "C"]
    rows: list[dict[str, Any]] = []

    for i in range(1, num_students + 1):
        student_id = f"STU{1000 + i:04d}"
        dept = dept_codes[(i - 1) % len(dept_codes)]
        section = sections[(i - 1) % len(sections)]
        # Assign academic year / class cohort
        class_name = f"{dept}-{section}"
        first = FIRST_NAMES[int(rng.integers(0, len(FIRST_NAMES)))]
        last = LAST_NAMES[int(rng.integers(0, len(LAST_NAMES)))]
        # Current semester is 6 so all 550 students have full 1..6 semester history
        current_semester = 6
        email = f"{first.lower()}.{last.lower()}.{student_id.lower()}@university.edu"
        rows.append(
            {
                "student_id": student_id,
                "name": f"{first} {last}",
                "department": dept,
                "current_semester": current_semester,
                "class": class_name,
                "section": section,
                "email": email,
                "admission_year": 2023,
            }
        )
    return pd.DataFrame(rows)


def build_manual_verification_cases() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Create 25 deterministic students for manual grade & attendance verification.

    Returns:
        manual_students_df: student rows to include in students_raw.csv
        manual_records_df: academic records to include in academic_records_raw.csv
        expected_df: data/manual_verification.csv with expected totals, grades, attendance
    """
    # (id, name, dept, sem, sec, internal, external, assignment, practical, max_total, conducted, attended, status)
    cases = [
        ("MAN001", "Manual Verify 01", "CSE", 1, "A", 19.0, 48.0, 10.0, 18.0, 100, 50, 46, "Present"),   # 95% -> O
        ("MAN002", "Manual Verify 02", "CSE", 1, "A", 18.0, 45.0, 9.0, 18.0, 100, 40, 32, "Present"),    # 90% exact -> O
        ("MAN003", "Manual Verify 03", "CSE", 1, "A", 18.0, 44.5, 9.0, 18.0, 100, 40, 30, "Present"),    # 89.5% -> A+, exact 75% att
        ("MAN004", "Manual Verify 04", "ECE", 1, "A", 16.0, 40.0, 8.0, 16.0, 100, 50, 37, "Present"),    # 80% exact -> A+, 74% att (LOW)
        ("MAN005", "Manual Verify 05", "ECE", 1, "B", 16.0, 39.0, 8.0, 16.0, 100, 100, 59, "Present"),   # 79% -> A, 59% att (CRITICAL)
        ("MAN006", "Manual Verify 06", "ECE", 1, "B", 14.0, 35.0, 7.0, 14.0, 100, 50, 45, "Present"),    # 70% exact -> A, 90% att
        ("MAN007", "Manual Verify 07", "ME", 1, "A", 13.0, 33.0, 6.0, 13.0, 100, 60, 45, "Present"),     # 65% -> B+, exact 75% att
        ("MAN008", "Manual Verify 08", "ME", 1, "B", 12.0, 30.0, 6.0, 12.0, 100, 40, 34, "Present"),     # 60% exact -> B+, 85% att
        ("MAN009", "Manual Verify 09", "ME", 1, "C", 11.0, 28.0, 5.0, 11.0, 100, 50, 41, "Present"),     # 55% -> B
        ("MAN010", "Manual Verify 10", "CE", 1, "A", 10.0, 25.0, 5.0, 10.0, 100, 50, 39, "Present"),     # 50% exact -> B
        ("MAN011", "Manual Verify 11", "CE", 1, "B", 9.0, 23.0, 4.0, 9.0, 100, 50, 38, "Present"),       # 45% -> C
        ("MAN012", "Manual Verify 12", "CE", 1, "C", 8.0, 20.0, 4.0, 8.0, 100, 20, 15, "Present"),       # 40% exact -> C, exact 75% att
        ("MAN013", "Manual Verify 13", "IT", 1, "A", 8.0, 19.0, 4.0, 8.0, 100, 40, 28, "Present"),       # 39% -> F (FAIL), 70% att
        ("MAN014", "Manual Verify 14", "IT", 1, "B", 5.0, 12.0, 3.0, 5.0, 100, 40, 22, "Present"),       # 25% -> F (FAIL), 55% att
        ("MAN015", "Manual Verify 15", "IT", 1, "C", 0.0, 0.0, 0.0, 0.0, 100, 40, 26, "Absent"),         # Absent -> AB
        ("MAN016", "Manual Verify 16", "CSE", 1, "B", 16.0, np.nan, 8.0, 16.0, 100, 50, 40, "Present"),  # Missing external -> INC
        ("MAN017", "Manual Verify 17", "CSE", 1, "C", 17.0, 42.0, 8.0, 17.0, 100, 50, 44, "Present"),    # 84% tie #1 -> A+
        ("MAN018", "Manual Verify 18", "CSE", 1, "C", 17.0, 42.0, 8.0, 17.0, 100, 50, 43, "Present"),    # 84% tie #2 -> A+
        ("MAN019", "Manual Verify 19", "ECE", 1, "C", 15.0, 36.0, 7.0, 14.0, 100, 0, 0, "Present"),      # 72% -> A, zero classes conducted -> 0%
        ("MAN020", "Manual Verify 20", "IT", 1, "A", 20.0, 50.0, 10.0, 20.0, 100, 50, 50, "Present"),    # 100% -> O, 100% att
        ("MAN021", "Manual Verify 21", "CSE", 2, "A", 18.0, 46.0, 9.0, 19.0, 100, 50, 47, "Present"),    # 92% -> O
        ("MAN022", "Manual Verify 22", "ECE", 2, "A", 15.0, 38.0, 8.0, 15.0, 100, 50, 37, "Present"),    # 76% -> A, 74% att
        ("MAN023", "Manual Verify 23", "ME", 2, "A", 13.0, 34.0, 7.0, 14.0, 100, 50, 40, "Present"),     # 68% -> B+
        ("MAN024", "Manual Verify 24", "CSE", 5, "A", 27.0, 63.0, 18.0, 27.0, 150, 60, 54, "Present"),   # 135/150 = 90% -> O
        ("MAN025", "Manual Verify 25", "CE", 5, "A", 11.0, 26.0, 8.0, 12.0, 150, 60, 45, "Present"),     # 57/150 = 38% -> F, exact 75% att
    ]

    subject_lookup = build_subjects_catalog()
    student_rows = []
    record_rows = []
    expected_rows = []

    for sid, name, dept, sem, sec, m_int, m_ext, m_asg, m_prc, max_tot, cond, att, status in cases:
        sub = subject_lookup[
            (subject_lookup["department"] == dept)
            & (subject_lookup["semester"] == sem)
            & (subject_lookup["max_total_marks"] == max_tot)
        ].iloc[0]

        student_rows.append(
            {
                "student_id": sid,
                "name": name,
                "department": dept,
                "current_semester": sem,
                "class": f"{dept}-{sec}",
                "section": sec,
                "email": f"{sid.lower()}@university.edu",
                "admission_year": 2023,
            }
        )

        record_rows.append(
            {
                "student_id": sid,
                "name": name,
                "department": dept,
                "semester": sem,
                "class": f"{dept}-{sec}",
                "section": sec,
                "subject_code": sub["subject_code"],
                "subject_name": sub["subject_name"],
                "credits": int(sub["credits"]),
                "internal_marks": m_int,
                "external_marks": m_ext,
                "assignment_marks": m_asg,
                "practical_marks": m_prc,
                "max_internal": int(sub["max_internal"]),
                "max_external": int(sub["max_external"]),
                "max_assignment": int(sub["max_assignment"]),
                "max_practical": int(sub["max_practical"]),
                "max_total_marks": int(sub["max_total_marks"]),
                "classes_conducted": cond,
                "classes_attended": att,
                "exam_status": status,
            }
        )

        has_missing = pd.isna(m_int) or pd.isna(m_ext) or pd.isna(m_asg) or pd.isna(m_prc)
        if status == "Absent" or has_missing:
            tot_marks = None
            pct = None
        else:
            tot_marks = round(float(m_int + m_ext + m_asg + m_prc), 2)
            pct = round((tot_marks / max_tot) * 100.0, 2)

        grade_info = map_grade(pct, exam_status=status, has_missing_marks=has_missing)
        att_pct = compute_attendance_pct(att, cond)
        # Note: strictly < 75% is flagged as low attendance; zero classes conducted is flagged separately
        low_att_flag = bool(cond > 0 and att_pct < THRESHOLDS.attendance_min_pct)

        expected_rows.append(
            {
                "student_id": sid,
                "subject_code": sub["subject_code"],
                "semester": sem,
                "internal_marks": m_int,
                "external_marks": m_ext,
                "assignment_marks": m_asg,
                "practical_marks": m_prc,
                "max_total_marks": max_tot,
                "expected_total_marks": tot_marks,
                "expected_percentage": pct,
                "exam_status": status,
                "expected_grade": grade_info["grade"],
                "expected_result_status": grade_info["result_status"],
                "expected_grade_points": grade_info["grade_points"],
                "classes_conducted": cond,
                "classes_attended": att,
                "expected_attendance_pct": att_pct,
                "expected_low_attendance_flag": low_att_flag,
            }
        )

    return pd.DataFrame(student_rows), pd.DataFrame(record_rows), pd.DataFrame(expected_rows)


def generate_academic_records(
    rng: np.random.Generator,
    students_df: pd.DataFrame,
    subjects_df: pd.DataFrame,
) -> pd.DataFrame:
    """Generate realistic multi-semester marks and attendance records for all 550 students."""
    # Pre-group subjects by (department, semester)
    grouped_subjects = {
        (dept, sem): grp.to_dict("records")
        for (dept, sem), grp in subjects_df.groupby(["department", "semester"])
    }

    records: list[dict[str, Any]] = []

    # Assign each student a latent ability & attendance propensity + semester trajectory
    for idx, stu in students_df.iterrows():
        sid = stu["student_id"]
        dept = stu["department"]
        ability = float(np.clip(rng.normal(0.68, 0.14), 0.25, 0.96))
        att_propensity = float(np.clip(rng.normal(0.83, 0.10), 0.45, 0.99))

        # Inject a subset of students with intentional improvement or decline trajectories
        trajectory_type = idx % 10
        for sem in range(1, 7):
            sem_shift = 0.0
            if trajectory_type == 0:  # improving student
                sem_shift = (sem - 1) * 0.035
            elif trajectory_type == 1:  # declining student (triggers performance decline alert)
                sem_shift = -(sem - 1) * 0.045

            sem_ability = float(np.clip(ability + sem_shift, 0.20, 0.98))
            sem_att = float(np.clip(att_propensity + (sem_shift * 0.5), 0.40, 0.99))

            for sub in grouped_subjects[(dept, sem)]:
                # Subject difficulty factor (some subjects deliberately harder for difficulty analysis)
                is_hard_subject = sub["subject_code"].endswith("02") or sub["subject_code"].endswith("05")
                diff_penalty = -0.10 if is_hard_subject else 0.02

                # Exam absence (~3.5% chance, higher if low attendance)
                absent_prob = 0.08 if sem_att < 0.65 else 0.025
                is_absent = bool(rng.random() < absent_prob)

                conducted = int(rng.integers(36, 61))
                attended = int(np.clip(round(conducted * (sem_att + rng.normal(0, 0.04))), 0, conducted))

                max_int = int(sub["max_internal"])
                max_ext = int(sub["max_external"])
                max_asg = int(sub["max_assignment"])
                max_prc = int(sub["max_practical"])

                if is_absent:
                    exam_status = "Absent"
                    m_int, m_ext, m_asg, m_prc = 0.0, 0.0, 0.0, 0.0
                else:
                    exam_status = "Present"
                    # Positive correlation between attendance and marks
                    att_ratio = attended / conducted if conducted > 0 else 0.5
                    perf_mean = float(np.clip(sem_ability + diff_penalty + (att_ratio - 0.80) * 0.25, 0.18, 0.98))
                    noise = float(rng.normal(0, 0.07))
                    score_ratio = float(np.clip(perf_mean + noise, 0.12, 0.99))

                    m_int = round(float(np.clip(score_ratio + rng.normal(0, 0.04), 0.1, 1.0) * max_int), 1)
                    m_ext = round(float(np.clip(score_ratio + rng.normal(0, 0.05), 0.1, 1.0) * max_ext), 1)
                    m_asg = round(float(np.clip(score_ratio + rng.normal(0, 0.04), 0.1, 1.0) * max_asg), 1)
                    m_prc = round(float(np.clip(score_ratio + rng.normal(0, 0.04), 0.1, 1.0) * max_prc), 1)

                records.append(
                    {
                        "student_id": sid,
                        "name": stu["name"],
                        "department": dept,
                        "semester": sem,
                        "class": stu["class"],
                        "section": stu["section"],
                        "subject_code": sub["subject_code"],
                        "subject_name": sub["subject_name"],
                        "credits": int(sub["credits"]),
                        "internal_marks": m_int,
                        "external_marks": m_ext,
                        "assignment_marks": m_asg,
                        "practical_marks": m_prc,
                        "max_internal": max_int,
                        "max_external": max_ext,
                        "max_assignment": max_asg,
                        "max_practical": max_prc,
                        "max_total_marks": int(sub["max_total_marks"]),
                        "classes_conducted": conducted,
                        "classes_attended": attended,
                        "exam_status": exam_status,
                    }
                )

    df = pd.DataFrame(records)

    # Inject explicit exact-75% attendance cases (e.g. 30/40, 45/60) across regular students
    exact_75_indices = df.index[(df["exam_status"] == "Present")].to_numpy()[:15]
    for idx in exact_75_indices:
        df.at[idx, "classes_conducted"] = 40
        df.at[idx, "classes_attended"] = 30

    # Inject explicit tie-in-marks pairs within same dept/semester/subject
    for dept in DEPARTMENTS:
        sub_mask = (df["department"] == dept) & (df["semester"] == 6) & (df["exam_status"] == "Present")
        cand = df[sub_mask].head(2).index.tolist()
        if len(cand) == 2:
            df.loc[cand, ["internal_marks", "external_marks", "assignment_marks", "practical_marks"]] = [18.0, 45.0, 9.0, 18.0]

    return df


def inject_dirty_data(
    rng: np.random.Generator,
    students_df: pd.DataFrame,
    records_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Deliberately inject all required dirty data anomalies into raw CSVs."""
    students_dirty = students_df.copy()
    records_dirty = records_df.copy()

    # Reserve non-MAN rows so manual verification rows stay clean for ground-truth testing
    reg_mask = records_dirty["student_id"].str.startswith("STU")
    reg_indices = records_dirty.index[reg_mask].to_numpy()
    chosen = rng.choice(reg_indices, size=140, replace=False)

    # 1. Missing marks (30 rows)
    missing_idx = chosen[:30]
    for i, idx in enumerate(missing_idx):
        col = ["internal_marks", "external_marks", "assignment_marks", "practical_marks"][i % 4]
        records_dirty.at[idx, "exam_status"] = "Present"
        records_dirty.at[idx, col] = np.nan

    # 2. Marks above maximum (20 rows)
    over_marks_idx = chosen[30:50]
    for idx in over_marks_idx:
        records_dirty.at[idx, "exam_status"] = "Present"
        records_dirty.at[idx, "internal_marks"] = float(records_dirty.at[idx, "max_internal"]) + 8.0
        records_dirty.at[idx, "external_marks"] = float(records_dirty.at[idx, "max_external"]) + 12.0

    # 3. Attendance above 100% (18 rows)
    over_att_idx = chosen[50:68]
    for idx in over_att_idx:
        conducted = max(int(records_dirty.at[idx, "classes_conducted"]), 30)
        records_dirty.at[idx, "classes_conducted"] = conducted
        records_dirty.at[idx, "classes_attended"] = conducted + 7

    # 4. Negative attendance (12 rows)
    neg_att_idx = chosen[68:80]
    for idx in neg_att_idx:
        records_dirty.at[idx, "classes_attended"] = -5

    # 5. Zero classes conducted (15 rows)
    zero_att_idx = chosen[80:95]
    for idx in zero_att_idx:
        records_dirty.at[idx, "classes_conducted"] = 0
        records_dirty.at[idx, "classes_attended"] = 0

    # 6. Missing student IDs (10 rows)
    missing_sid_idx = chosen[95:105]
    for idx in missing_sid_idx:
        records_dirty.at[idx, "student_id"] = np.nan

    # 7. Duplicate academic records (25 rows)
    dup_rec_rows = records_dirty.loc[chosen[105:130]].copy()
    records_dirty = pd.concat([records_dirty, dup_rec_rows], ignore_index=True)

    # 8. Duplicate student IDs in students_raw.csv (12 rows) + 2 missing student_id rows
    dup_stu_rows = students_dirty[students_dirty["student_id"].str.startswith("STU")].head(12).copy()
    students_dirty = pd.concat([students_dirty, dup_stu_rows], ignore_index=True)

    summary = {
        "missing_marks_injected": len(missing_idx),
        "marks_above_max_injected": len(over_marks_idx),
        "attendance_above_100_injected": len(over_att_idx),
        "negative_attendance_injected": len(neg_att_idx),
        "zero_classes_conducted_injected": len(zero_att_idx),
        "missing_student_id_injected": len(missing_sid_idx),
        "duplicate_record_rows_injected": len(dup_rec_rows),
        "duplicate_student_rows_injected": len(dup_stu_rows),
    }
    return students_dirty, records_dirty, summary


def main() -> None:
    """Run Phase 1 data generation and write raw CSVs + manual verification CSV."""
    ensure_directories()
    rng = np.random.default_rng(RANDOM_SEED)

    logger.info("Building subjects catalog across 5 departments and 6 semesters...")
    subjects_df = build_subjects_catalog()

    logger.info("Generating %d synthetic students...", NUM_STUDENTS)
    students_clean = generate_students(rng, NUM_STUDENTS)

    logger.info("Generating academic marks & attendance records...")
    records_clean = generate_academic_records(rng, students_clean, subjects_df)

    logger.info("Building 25 manually verifiable student test cases...")
    man_students, man_records, manual_expected = build_manual_verification_cases()

    students_combined = pd.concat([students_clean, man_students], ignore_index=True)
    records_combined = pd.concat([records_clean, man_records], ignore_index=True)

    logger.info("Injecting deliberate dirty data anomalies for Phase 3 & 4 testing...")
    students_raw, records_raw, dirty_summary = inject_dirty_data(rng, students_combined, records_combined)

    # Save raw CSV files
    subjects_path = DATA_RAW_DIR / "subjects_raw.csv"
    students_path = DATA_RAW_DIR / "students_raw.csv"
    records_path = DATA_RAW_DIR / "academic_records_raw.csv"
    manual_path = DATA_DIR / "manual_verification.csv"
    manifest_path = DATA_RAW_DIR / "generation_summary.json"

    subjects_df.to_csv(subjects_path, index=False)
    students_raw.to_csv(students_path, index=False)
    records_raw.to_csv(records_path, index=False)
    manual_expected.to_csv(manual_path, index=False)

    manifest = {
        "seed": RANDOM_SEED,
        "regular_students": NUM_STUDENTS,
        "manual_verification_students": len(manual_expected),
        "total_unique_students_expected": NUM_STUDENTS + len(manual_expected),
        "subjects_count": len(subjects_df),
        "raw_student_rows": len(students_raw),
        "raw_academic_record_rows": len(records_raw),
        "dirty_data_injected": dirty_summary,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    logger.info("Phase 1 complete:")
    logger.info("  - %s (%d rows)", subjects_path.name, len(subjects_df))
    logger.info("  - %s (%d rows)", students_path.name, len(students_raw))
    logger.info("  - %s (%d rows)", records_path.name, len(records_raw))
    logger.info("  - %s (%d rows)", manual_path.name, len(manual_expected))


if __name__ == "__main__":
    main()
