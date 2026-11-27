# KPI Documentation

> **Note:** Default threshold values (`75%`, `60%`, `40%`, `90%`) are configurable in `.env` / `python/config.py`, Oracle `CONFIG_THRESHOLDS`, and Power BI `Param_AttendanceThreshold`. Institutional rules always take priority.

| KPI Name | Business Definition | Formula / Logic | Implementation |
|---|---|---|---|
| **Total Students** | Distinct count of enrolled students | `COUNT(DISTINCT student_id)` | `analytics.py`, `dax_measures.dax` |
| **Total Subjects** | Distinct count of active subjects | `COUNT(DISTINCT subject_code)` | `analytics.py`, `dax_measures.dax` |
| **Total Evaluations** | Count of student-subject records | `COUNT(*)` | `sql/07_analytics_queries.sql` |
| **Total Marks** | Sum of mark components (NULL if Absent or Missing Marks) | `internal + external + assignment + practical` | `clean_transform.py`, `SP_CALCULATE_RESULTS` |
| **Marks Percentage (%)** | Normalized percentage relative to subject max marks | `(total_marks / max_total_marks) * 100` | `clean_transform.py`, `SP_CALCULATE_RESULTS` |
| **Class / Dept Average (%)** | Mean percentage across evaluated subjects in scope | `AVG(percentage)` | `sql/07_analytics_queries.sql`, `dax_measures.dax` |
| **Pass Percentage (%)** | Share of evaluations achieving `PASS` status | `(COUNT(result_status = 'PASS') / Total Evaluations) * 100` | `sql/07_analytics_queries.sql`, `dax_measures.dax` |
| **Failed Count** | Number of evaluations scored below `PASS_MARK_PCT` (`40%`) | `COUNT(result_status = 'FAIL')` | `alerts.py`, `dax_measures.dax` |
| **Attendance Percentage (%)** | Safe attendance ratio (returns `0` when `classes_conducted = 0`) | `IF(conducted > 0, (attended / conducted) * 100, 0)` | `FN_ATTENDANCE_PCT`, `compute_attendance_pct` |
| **Students Below Threshold** | Distinct students with attendance strictly `< ATTENDANCE_MIN_PCT` (`75%`); exact `75%` is NOT flagged | `COUNT(DISTINCT student_id WHERE conducted > 0 AND att_pct < 75%)` | `VW_ATTENDANCE_SHORTAGE`, `alerts.py` |
| **Critical Attendance Count** | Students with attendance strictly `< ATTENDANCE_CRITICAL_PCT` (`60%`) | `COUNT(DISTINCT student_id WHERE conducted > 0 AND att_pct < 60%)` | `SP_GENERATE_ALERTS`, `alerts.py` |
| **Overall / Dept / Subject Rank** | Equitable tie-safe rank among zero-backlog students | `DENSE_RANK() OVER (ORDER BY avg_pct DESC)` / `RANKX(..., DENSE)` | `analytics.py`, `sql/07_analytics_queries.sql` |
| **Overall Topper** | Highest average percentage among eligible students | `MAX(Student Avg Marks %)` | `VW_TOPPERS`, `dax_measures.dax` |
| **Subject Difficulty Rating** | Categorizes hard subjects based on low class average | `HIGH_DIFFICULTY` if `avg_pct < 55%`; `MODERATE` if `< 70%`; else `NORMAL` | `analytics.py`, `sql/07_analytics_queries.sql` |
| **Performance Category** | Tier classification of academic achievement | `Excellent (>=85%)`, `Good (70-84.99%)`, `Average (50-69.99%)`, `Poor (<50%)` | `FN_PERF_CATEGORY`, `categorize_performance` |
| **Semester-over-Semester Delta** | Change in student or cohort avg % vs prior semester | `curr_sem_avg_pct - prev_sem_avg_pct` (`LAG()`) | `analytics.py`, `sql/07_analytics_queries.sql` |
| **Performance Decline Alert** | Flagged when student avg drops by `>= 10` percentage points | `(prev_sem_avg - curr_sem_avg) >= DECLINE_ALERT_DROP_PCT` | `SP_GENERATE_ALERTS`, `alerts.py` |
| **Attendance Band Avg Marks** | Academic comparison across attendance bands | Mean `percentage` grouped by `>90%`, `75-90%`, `<75%` | `analytics.py`, `sql/07_analytics_queries.sql` |
| **Outlier Detection (IQR / Z-Score)** | Flags extreme subject scores | `pct < Q1 - 1.5*IQR OR pct > Q3 + 1.5*IQR` or `|z| > 2.5` | `clean_transform.py` |
