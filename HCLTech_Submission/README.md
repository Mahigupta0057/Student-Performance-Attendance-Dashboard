# HCLTech Assessment Submission — Student Performance and Attendance Dashboard

**Domain:** HR and Education Analytics  
**Tech Stack:** Python, Pandas, Streamlit, Oracle SQL / PL-SQL, Power BI (DAX & Star Schema), Pytest

## Contents of `HCLTech_Submission/`

| File / Folder | Description |
|---|---|
| `Student_Performance_Attendance_Project_Report.pdf` | Complete submission-ready PDF report (cover page, TOC, code, outputs, screenshots, DB design, testing) |
| `Student_Performance_Attendance_Project_Report.docx` | Editable Microsoft Word version of the complete project report |
| `Complete_Source_Code.txt` | Full source code of Python pipeline, Streamlit app, Oracle SQL/PL-SQL, Power BI DAX, and pytest suite |
| `Project_Execution_Output.txt` | Captured live execution outputs, analytics tables, data-quality report, and pytest summary |
| `Student_Dataset_20.csv` | Exact 20-student demonstration dataset (`STU1001`–`STU1020`, 839 subject-wise rows) matching Streamlit |
| `Grade_Verification_20_Students.csv` | 20-student edge-case & grade verification matrix (`MAN001`–`MAN020`, 20/20 matched) |
| `Dashboard_Screenshots/` | Live localhost Streamlit screenshots + Matplotlib/Seaborn analytics charts |
| `Complete_Project_Submission.zip` | Clean full-project archive (source, datasets, SQL, Power BI specs, docs, reports, screenshots) |

## Pending Deliverables (Environment Dependencies)
- **Oracle Live Execution:** No local Oracle Database server was installed in the assessment environment; all 8 SQL/PL-SQL scripts are ready in `sql/` and verified via `python/load_to_oracle.py --dry-run`.
- **Power BI Desktop `.pbix` File:** Power BI Desktop `.pbix` binaries cannot be authored headlessly without the Windows Power BI Desktop GUI. Complete Power BI star-schema CSVs (`data/cleaned/pbi_*.csv`), `powerbi/star_schema.md`, `powerbi/dax_measures.dax`, `powerbi/theme.json`, `powerbi/dashboard_spec.md`, and `powerbi/setup_guide.md` are included.

## Recommended File to Upload
Upload **`Complete_Project_Submission.zip`** (or **`Student_Performance_Attendance_Project_Report.pdf`** if the portal accepts a single report document).
