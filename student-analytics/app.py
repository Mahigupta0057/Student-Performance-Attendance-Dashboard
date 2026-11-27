from pathlib import Path
import pandas as pd
import streamlit as st

# ---------------------------------------------------------
# Student Academic Performance Analytics System
# ---------------------------------------------------------
st.set_page_config(
    page_title="Student Academic Performance Analytics",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "cleaned"


def find_csv(filename: str):
    """Find a CSV in data/cleaned or any subfolder."""
    if not DATA_DIR.exists():
        return None
    matches = list(DATA_DIR.rglob(filename))
    return matches[0] if matches else None


@st.cache_data
def load_csv(filename: str):
    path = find_csv(filename)
    if path is None:
        return None
    try:
        return pd.read_csv(path, low_memory=False)
    except Exception as exc:
        st.error(f"Could not read {filename}: {exc}")
        return None


def as_numeric(series):
    return pd.to_numeric(series, errors="coerce")


def yes_mask(series):
    if series is None:
        return pd.Series(dtype=bool)
    return (
        series.astype(str).str.strip().str.lower()
        .isin(["true", "1", "yes", "y", "pass", "passed"])
    )


# Load the star-schema exports first, then fall back to cleaned results.
fact = load_csv("pbi_fact_academic_performance.csv")
students = load_csv("pbi_dim_student.csv")
subjects = load_csv("pbi_dim_subject.csv")

if fact is None:
    fact = load_csv("student_results_cleaned.csv")

if fact is None:
    st.error(
        "Academic performance CSV was not found. Expected "
        "`data/cleaned/pbi_fact_academic_performance.csv` or "
        "`data/cleaned/student_results_cleaned.csv`."
    )
    st.info(
        "Check that the CSV files are inside the project's "
        "`data/cleaned` folder (subfolders are also searched)."
    )
    st.stop()

df = fact.copy()
# Display only 20 students in the dashboard
if "student_id" in df.columns:
    selected_students = (
        df["student_id"]
        .dropna()
        .drop_duplicates()
        .head(20)
    )

    df = df[df["student_id"].isin(selected_students)].copy()
# Join dimension labels when the fact file only contains codes.
if students is not None and "student_id" in df.columns and "student_id" in students.columns:
    student_cols = [
        c for c in ["student_id", "name", "department", "dept_code",
                    "current_semester", "class_name", "class", "section_code", "section"]
        if c in students.columns
    ]
    if len(student_cols) > 1:
        student_dim = students[student_cols].drop_duplicates("student_id")
        df = df.merge(student_dim, on="student_id", how="left", suffixes=("", "_dim"))

if subjects is not None and "subject_code" in df.columns and "subject_code" in subjects.columns:
    subject_cols = [
        c for c in ["subject_code", "subject_name", "dept_code", "department",
                    "semester", "credits"]
        if c in subjects.columns
    ]
    if len(subject_cols) > 1:
        subject_dim = subjects[subject_cols].drop_duplicates("subject_code")
        df = df.merge(subject_dim, on="subject_code", how="left", suffixes=("", "_subject"))

# Standardize useful display columns without changing source files.
if "name" not in df.columns and "student_name" in df.columns:
    df["name"] = df["student_name"]
if "department" not in df.columns and "dept_code" in df.columns:
    df["department"] = df["dept_code"]
if "subject_name" not in df.columns and "subject_code" in df.columns:
    df["subject_name"] = df["subject_code"]
if "semester" not in df.columns and "current_semester" in df.columns:
    df["semester"] = df["current_semester"]

for col in ["percentage", "attendance_pct", "total_marks", "max_total_marks",
            "internal_marks", "external_marks", "assignment_marks", "practical_marks"]:
    if col in df.columns:
        df[col] = as_numeric(df[col])

st.title("🎓 Student Academic Performance Analytics System")
st.caption("Academic results, attendance monitoring and student performance insights")

# Sidebar filters
st.sidebar.header("Dashboard Filters")
filtered = df.copy()

def add_filter(frame, column, label):
    if column in frame.columns:
        values = frame[column].dropna().astype(str).unique().tolist()
        values = sorted(values)
        selected = st.sidebar.multiselect(f"Select {label}", values, default=values)
        if selected:
            return frame[frame[column].astype(str).isin(selected)]
    return frame

filtered = add_filter(filtered, "department", "Department")
filtered = add_filter(filtered, "semester", "Semester")
filtered = add_filter(filtered, "subject_name", "Subject")
if "grade" in filtered.columns:
    filtered = add_filter(filtered, "grade", "Grade")

# Student search
if "student_id" in filtered.columns:
    search = st.sidebar.text_input("Search Student ID or Name").strip()
    if search:
        mask = filtered["student_id"].astype(str).str.contains(search, case=False, na=False)
        if "name" in filtered.columns:
            mask |= filtered["name"].astype(str).str.contains(search, case=False, na=False)
        filtered = filtered[mask]

if filtered.empty:
    st.warning("No records match the selected filters. Change or clear the filters.")
    st.stop()

# Metrics
student_count = filtered["student_id"].nunique() if "student_id" in filtered.columns else len(filtered)
subject_count = filtered["subject_code"].nunique() if "subject_code" in filtered.columns else (
    filtered["subject_name"].nunique() if "subject_name" in filtered.columns else 0
)
avg_percentage = filtered["percentage"].mean() if "percentage" in filtered.columns else None
avg_attendance = filtered["attendance_pct"].mean() if "attendance_pct" in filtered.columns else None

if "is_pass" in filtered.columns:
    pass_flags = yes_mask(filtered["is_pass"])
    pass_rate = pass_flags.mean() * 100
elif "result_status" in filtered.columns:
    pass_rate = filtered["result_status"].astype(str).str.lower().isin(["pass", "passed"]).mean() * 100
else:
    pass_rate = None

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Students", f"{student_count:,}")
m2.metric("Subjects", f"{subject_count:,}")
m3.metric("Average Marks", f"{avg_percentage:.2f}%" if pd.notna(avg_percentage) else "N/A")
m4.metric("Pass Rate", f"{pass_rate:.2f}%" if pass_rate is not None else "N/A")
m5.metric("Avg. Attendance", f"{avg_attendance:.2f}%" if pd.notna(avg_attendance) else "N/A")

st.divider()

# Main dashboard tabs
overview_tab, performance_tab, attendance_tab, student_tab, data_tab = st.tabs(
    ["Overview", "Academic Performance", "Attendance", "Student Details", "Data Preview"]
)

with overview_tab:
    left, right = st.columns(2)

    with left:
        st.subheader("Grade Distribution")
        if "grade" in filtered.columns:
            grade_counts = filtered["grade"].fillna("Not available").astype(str).value_counts()
            st.bar_chart(grade_counts)
        else:
            st.info("Grade column is not available in this dataset.")

    with right:
        st.subheader("Department-wise Average")
        if "department" in filtered.columns and "percentage" in filtered.columns:
            dept_avg = (
                filtered.groupby("department", dropna=False)["percentage"]
                .mean().sort_values(ascending=False)
            )
            st.bar_chart(dept_avg)
        else:
            st.info("Department or percentage column is not available.")

    st.subheader("Quick Insights")
    insight_cols = st.columns(3)
    if "is_low_attendance" in filtered.columns:
        low_count = int(yes_mask(filtered["is_low_attendance"]).sum())
        insight_cols[0].metric("Low Attendance Records", f"{low_count:,}")
    elif "attendance_pct" in filtered.columns:
        low_count = int((filtered["attendance_pct"] < 75).sum())
        insight_cols[0].metric("Records Below 75% Attendance", f"{low_count:,}")
    else:
        insight_cols[0].metric("Low Attendance", "N/A")

    if "result_status" in filtered.columns:
        absent_count = int(filtered["result_status"].astype(str).str.lower().eq("absent").sum())
        insight_cols[1].metric("Absent Records", f"{absent_count:,}")
    elif "exam_status" in filtered.columns:
        absent_count = int(filtered["exam_status"].astype(str).str.lower().eq("absent").sum())
        insight_cols[1].metric("Absent Records", f"{absent_count:,}")
    else:
        insight_cols[1].metric("Absent Records", "N/A")

    if "is_missing_marks" in filtered.columns:
        missing_count = int(yes_mask(filtered["is_missing_marks"]).sum())
        insight_cols[2].metric("Missing Mark Records", f"{missing_count:,}")
    else:
        insight_cols[2].metric("Missing Mark Records", "N/A")

with performance_tab:
    st.subheader("Subject-wise Performance")
    if "subject_name" in filtered.columns and "percentage" in filtered.columns:
        subject_avg = (
            filtered.groupby("subject_name")["percentage"]
            .mean().sort_values(ascending=False)
        )
        st.bar_chart(subject_avg)
    else:
        st.info("Subject name or percentage column is unavailable.")

    st.subheader("Top 10 Students")
    if "student_id" in filtered.columns and "percentage" in filtered.columns:
        group_cols = ["student_id"]
        if "name" in filtered.columns:
            group_cols.append("name")
        if "department" in filtered.columns:
            group_cols.append("department")
        if "semester" in filtered.columns:
            group_cols.append("semester")
        topper = (
            filtered.groupby(group_cols, dropna=False)["percentage"]
            .mean().reset_index(name="average_percentage")
            .sort_values("average_percentage", ascending=False)
            .head(10)
        )
        topper.insert(0, "Rank", range(1, len(topper) + 1))
        st.dataframe(topper, use_container_width=True, hide_index=True)
    else:
        st.info("Student ID or percentage column is unavailable.")

    if "is_pass" in filtered.columns:
        st.subheader("Pass / Not-Pass Records")
        pass_fail = pd.Series({
            "Pass": int(yes_mask(filtered["is_pass"]).sum()),
            "Not Pass": int((~yes_mask(filtered["is_pass"])).sum()),
        })
        st.bar_chart(pass_fail)

with attendance_tab:
    st.subheader("Attendance Analysis")
    if "attendance_pct" in filtered.columns:
        attendance_values = filtered["attendance_pct"].dropna()
        if not attendance_values.empty:
            a1, a2, a3 = st.columns(3)
            a1.metric("Highest Attendance", f"{attendance_values.max():.2f}%")
            a2.metric("Lowest Attendance", f"{attendance_values.min():.2f}%")
            a3.metric("Below 75%", f"{int((attendance_values < 75).sum()):,}")

            if "student_id" in filtered.columns:
                low = filtered[filtered["attendance_pct"] < 75].copy()
                display_cols = [
                    c for c in ["student_id", "name", "department", "semester",
                                "subject_name", "attendance_pct"]
                    if c in low.columns
                ]
                st.subheader("Students / Records Below 75%")
                st.dataframe(
                    low[display_cols].sort_values("attendance_pct"),
                    use_container_width=True,
                    hide_index=True,
                )
        else:
            st.info("Attendance percentage values are empty.")
    else:
        st.info("The attendance_pct column is unavailable in the selected data.")

with student_tab:
    st.subheader("Student Academic Records")
    display_cols = [
        c for c in ["student_id", "name", "department", "semester", "subject_name",
                    "internal_marks", "external_marks", "assignment_marks",
                    "practical_marks", "total_marks", "max_total_marks",
                    "percentage", "grade", "result_status", "attendance_pct"]
        if c in filtered.columns
    ]
    if display_cols:
        st.dataframe(filtered[display_cols], use_container_width=True, hide_index=True)
    else:
        st.dataframe(filtered, use_container_width=True, hide_index=True)

with data_tab:
    st.subheader("Dataset Preview")
    st.write(f"Showing {len(filtered):,} filtered rows from {len(df):,} source rows.")
    st.dataframe(filtered.head(500), use_container_width=True, hide_index=True)
    csv_bytes = filtered.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download filtered data as CSV",
        data=csv_bytes,
        file_name="student_analytics_filtered_data.csv",
        mime="text/csv",
    )

st.divider()
st.caption("Student Academic Performance Analytics System | Built with Python, Pandas and Streamlit")
