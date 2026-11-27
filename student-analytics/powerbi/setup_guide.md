# Power BI Desktop Step-by-Step Build Guide

Follow these steps to assemble the `.pbix` report in Power BI Desktop in under 30 minutes using the pre-built star-schema exports, theme, and DAX library.

## Step 1: Load the Star-Schema Data
### Option A: Using Export-Ready CSVs (Fastest Local Setup)
1. Open **Power BI Desktop** -> **Get Data** -> **Text/CSV**.
2. Load all 5 files from `student-analytics/data/cleaned/`:
   - `pbi_fact_academic_performance.csv`
   - `pbi_dim_department.csv`
   - `pbi_dim_student.csv`
   - `pbi_dim_subject.csv`
   - `pbi_dim_semester.csv`
3. Click **Transform Data** to open Power Query and verify data types:
   - `percentage`, `attendance_pct`, `internal_marks`, `external_marks`, `assignment_marks`, `practical_marks`, `total_marks`, `grade_points`: **Decimal Number**
   - `semester`, `classes_conducted`, `classes_attended`, `credits`, `result_id`: **Whole Number**
   - `is_low_attendance`, `is_critical_attendance`, `is_pass`, `is_missing_marks`: **True/False**
4. Click **Close & Apply**.

### Option B: Direct Oracle Database Connection
1. **Get Data** -> **Oracle database** (requires Oracle Client / ODAC configured).
2. Enter your server/DSN from `.env` (e.g., `localhost:1521/XEPDB1`).
3. Select views: `VW_FACT_ACADEMIC_PERFORMANCE`, `VW_DIM_DEPARTMENT`, `VW_DIM_STUDENT`, `VW_DIM_SUBJECT`.

## Step 2: Configure Star-Schema Relationships
1. Switch to **Model View**.
2. Verify the 4 active **Many-to-One (`*:1`)** single-direction relationships specified in `powerbi/star_schema.md`:
   - `pbi_fact_academic_performance[student_id]` -> `pbi_dim_student[student_id]`
   - `pbi_fact_academic_performance[subject_code]` -> `pbi_dim_subject[subject_code]`
   - `pbi_fact_academic_performance[dept_code]` -> `pbi_dim_department[dept_code]`
   - `pbi_fact_academic_performance[semester]` -> `pbi_dim_semester[semester]`
3. Right-click `pbi_dim_department[dept_name]` -> **Create hierarchy** (`Academic Hierarchy`), then add `semester_label` / `subject_name` (or create a unified hierarchy on the fact/bridge fields for `College > Department > Semester > Subject`).

## Step 3: Import the Theme & Create What-If Parameter
1. Go to **View** -> **Themes** -> **Browse for themes** -> select `powerbi/theme.json`.
2. Go to **Modeling** -> **New parameter** -> **Numeric range**:
   - Name: `Param_AttendanceThreshold`
   - Minimum: `50`, Maximum: `95`, Increment: `5`, Default: `75`.
3. Create a dedicated `_Measures` table (**Home -> Enter Data -> name `_Measures`**) and paste each measure from `powerbi/dax_measures.dax`.

## Step 4: Build the 4 Pages + Custom Tooltip
1. Rename Pages 1–4 as:
   - `Overall Academic Dashboard`
   - `Attendance Dashboard`
   - `Academic Performance Dashboard`
   - `Student Details Dashboard`
2. Add a 5th hidden page named `Tooltip_Student_QuickView` (**Page information -> Allow use as tooltip = On**).
3. Follow the exact visual-by-visual layout tables in `powerbi/dashboard_spec.md` for each page.
4. On `Student Details Dashboard`, drag `pbi_dim_student[student_id]` into the **Drill-through** filter well and enable **Keep all filters**.

## Step 5: Configure Bookmarks, Conditional Formatting & Export
1. Apply **Conditional formatting** (Background / Font color -> Field value -> `[Attendance Status Color]` / `[Result Status Color]`).
2. Open **View -> Bookmarks** and record:
   - `Executive Overview`
   - `At-Risk Focus` (with Attendance `<75%` or `FAIL` slicer applied)
   - `Reset All Filters`
3. Test drill-down, drill-through, and slicer filtering across all 4 pages, then save as `Student_Academic_Performance_Analytics.pbix`.
