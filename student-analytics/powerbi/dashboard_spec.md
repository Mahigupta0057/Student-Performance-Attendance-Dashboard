# Power BI 4-Page Dashboard Specification & Interactivity Design

## Global Slicers & Navigation Panel (Consistent Across Pages 1–3)
Place a collapsible/top filter bar on Pages 1–3 containing:
- **Department Slicer** (`pbi_dim_department[dept_name]`, Dropdown / Multi-select)
- **Semester Slicer** (`pbi_dim_semester[semester_label]`, Horizontal Tile / Chiclet)
- **Subject Slicer** (`pbi_dim_subject[subject_name]`, Searchable Dropdown)
- **Grade Slicer** (`pbi_fact_academic_performance[grade]`, Multi-select)
- **Student Search Slicer** (`pbi_dim_student[student_id]` & `student_name`, Search enabled)
- **Dynamic Header Banner**: Card bound to `[Dynamic Page Title]`
- **Bookmark Navigation Buttons**: `Overall` | `Attendance` | `Performance` | `Student Details` | `Reset Filters` | `At-Risk Focus`

---

## Page 1: Overall Academic Dashboard
**Purpose:** Executive institutional overview of student volume, academic standing, grade spread, and department benchmarks.

| Visual Type | Position | Fields / Measures | Formatting & Interactivity |
|---|---|---|---|
| **KPI Card 1** | Top Row | `[Total Students]` | Callout Navy `#1B365D` |
| **KPI Card 2** | Top Row | `[Total Subjects]` | Callout Navy `#1B365D` |
| **KPI Card 3** | Top Row | `[Class Average %]` | Suffix `%`, dynamic tooltip |
| **KPI Card 4** | Top Row | `[Pass %]` | Conditional color (`>=85%` Green, `<75%` Amber) |
| **KPI Card 5** | Top Row | `[Average Attendance %]` | Conditional color via `[Attendance Status Color]` |
| **KPI Card 6** | Top Row | `[Students Below Threshold]` | Highlighted Crimson `#C0392B` |
| **Clustered Column + Line Chart** | Mid Left | X: `dept_name`, Col Y: `[Class Average %]`, Line Y: `[Pass %]` | Drill-down enabled (`College > Dept > Sem > Subject`) |
| **Donut / Bar Chart** | Mid Right | Axis: `grade`, Value: `[Total Evaluations]` | Custom colors (`O`/`A+` Green, `F` Crimson, `AB` Grey) |
| **Stacked Bar Chart** | Bottom Left | Y: `dept_name`, Legend: `performance_category`, X: `[Total Evaluations]` | Shows Excellent/Good/Average/Poor split |
| **Summary Matrix** | Bottom Right | Rows: `dept_name`, Values: `[Total Students]`, `[Class Average %]`, `[Pass %]`, `[Failed Count]`, `[Average Attendance %]` | Data bars + conditional icons |

---

## Page 2: Attendance Dashboard
**Purpose:** Track attendance compliance against configurable institutional thresholds (75% / 60%), identify shortage students, and prove attendance-marks correlation.

| Visual Type | Position | Fields / Measures | Formatting & Interactivity |
|---|---|---|---|
| **KPI Cards (4)** | Top Row | `[Average Attendance %]`, `[Students Below Threshold]`, `[Critical Attendance Students]`, `[Shortage Evaluations Count]` | Dynamic threshold parameter slicer (`Param_AttendanceThreshold`) |
| **Clustered Bar Chart** | Mid Left | Y: `dept_name`, X: `[Average Attendance %]` | Constant vertical reference line at `75%` and `60%` |
| **Horizontal Bar Chart** | Mid Center | Y: `subject_name` (Top 10 lowest attendance), X: `[Average Attendance %]` | Conditional color `<75%` Amber/Red |
| **Histogram / Column Chart** | Mid Right | X: `Attendance Band` (`>90%`, `75-90%`, `<75%`), Y: `[Class Average %]` & `[Pass %]` | Demonstrates positive impact of attendance on scores |
| **Scatter Plot** | Bottom Left | X: `attendance_pct`, Y: `percentage`, Details: `student_id`, Legend: `dept_code` | Trend line ON, 75% vertical reference line |
| **Attendance Shortage Table** | Bottom Right | `student_id`, `student_name`, `dept_code`, `subject_name`, `semester`, `classes_conducted`, `classes_attended`, `attendance_pct` | Filtered `<75%` (`classes_conducted > 0`); conditional red/amber background; **Drill-through to Page 4** |

---

## Page 3: Academic Performance Dashboard
**Purpose:** Subject-level averages, topper leaderboards, failure/backlog diagnostics, and semester-over-semester performance trajectories.

| Visual Type | Position | Fields / Measures | Formatting & Interactivity |
|---|---|---|---|
| **KPI Cards (4)** | Top Row | `[Overall Topper Name]`, `[Overall Topper %]`, `[Failed Count]`, `[Semester Change %]` | Clear executive callouts |
| **Combo Line Chart** | Mid Left | X: `semester_label`, Y: `[Class Average %]`, `[Pass %]`, `[Average Attendance %]` | Tracks semester progression 1 -> 6 |
| **Bar Chart (Difficulty)** | Mid Right | Y: `subject_name` (Bottom 12 avg %), X: `[Class Average %]` | Reference line at `55%` (High Difficulty) |
| **Leaderboard Table: Top 10** | Bottom Left | `student_id`, `student_name`, `dept_code`, `[Student Avg Marks %]`, `[Student Overall Rank]`, `[Average Attendance %]` | Top 10 N-filter by `[Student Avg Marks %]`; Drill-through enabled |
| **Department Toppers Matrix** | Bottom Center | `dept_name`, `[Overall Topper Name]`, `[Overall Topper %]` | Highlights #1 per dept |
| **Pass / Fail & Backlog Table** | Bottom Right | `student_id`, `student_name`, `subject_name`, `semester`, `percentage`, `grade`, `result_status` | Conditional formatting on `FAIL`/`ABSENT`/`MISSING_MARKS`; Drill-through enabled |

---

## Page 4: Student Details Dashboard (Drill-Through Target + Direct ID Search)
**Purpose:** Individual 360-degree academic & attendance report card for advising and mentoring.

- **Drill-Through Configuration:** Add `pbi_dim_student[student_id]` to the Page 4 **Drill-through** well (plus a Top Search Slicer on `student_id` & `student_name` for direct lookup).
- **Back Button:** Top-left arrow action (`Back`).

| Visual Type | Position | Fields / Measures | Formatting |
|---|---|---|---|
| **Header Card** | Top | `[Selected Student Summary]` | Displays Name, ID, Overall Rank |
| **KPI Cards (5)** | Top Row | `[Student Avg Marks %]`, `[Average Attendance %]`, `[Student Overall Rank]`, `[Department Rank]`, `[Failed Count]` | Conditional color on attendance & fails |
| **Subject Marks Breakdown Table** | Center Left | `semester`, `subject_code`, `subject_name`, `internal_marks`, `external_marks`, `assignment_marks`, `practical_marks`, `total_marks`, `percentage`, `grade`, `result_status`, `attendance_pct` | Conditional formatting: Red for `FAIL` / `<75%` attendance |
| **Semester Comparison Line Chart** | Center Right | X: `semester_label`, Y: `[Class Average %]`, Secondary: `[Average Attendance %]` | Shows student trajectory across Sem 1–6 |
| **Component Split Clustered Bar** | Bottom | Axis: `subject_name`, Values: `internal_marks`, `external_marks`, `assignment_marks`, `practical_marks` | Helps pinpoint theory vs practical weaknesses |

---

## Cross-Cutting Interactivity Features
1. **Drill-Down:** `College > Department > Semester > Subject` hierarchy on Department & Subject charts.
2. **Drill-Through:** Right-click any `student_id` or `student_name` in Pages 1, 2, or 3 -> *Drill through -> Student Details Dashboard*.
3. **Custom Report Page Tooltip (`Tooltip_Student_QuickView`):** Hidden 320x200 page showing Student Name, Dept, Avg %, Attendance %, and Backlogs when hovering over scatter points or leaderboard rows.
4. **Conditional Formatting:**
   - Attendance `< 60%` = `#C0392B` (Crimson), `60% - <75%` = `#E68A00` (Amber), `>= 75%` = `#1E8449` (Green)
   - Result `FAIL` = `#C0392B`, `ABSENT` = `#7F8C8D`, `MISSING_MARKS` = `#8E44AD`, `PASS` = `#1E8449`
5. **Dynamic Titles:** All pages use `[Dynamic Page Title]` reflecting active Department & Semester slicers.
6. **Bookmarks:**
   - *Executive Overview* (default view)
   - *At-Risk Focus* (pre-filters Attendance `<75%` or `FAIL`)
   - *Reset All Filters* (clears all slicers)
7. **Export:** Enable Power BI visual header **Export data (.csv / .xlsx)** and **File -> Export to PDF** for sharing advisor packs.
