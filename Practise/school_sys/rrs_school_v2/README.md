# RRS High School H20 - School Management (Django)

Server-rendered Django app. Exams, mark entry, results, cards and imports are complete.

```bash
./run_local.sh            # empty school, login admin / password123
./run_local.sh --seed     # + complete test data (307 students from data/*.csv, staff, 2025 + 2026 exams, random marks)
```

Manual: `pip install -r requirements.txt && python manage.py migrate && python manage.py seed_data && python manage.py runserver`

**All seeded/imported accounts use `password123`**: `admin`, `shahjahan` (headmaster), teachers `saikat`, `suma`, `mitun`, `khalis`, `ajkar`, `maynul`, `nusrot`, `rujyna`, staff `taohidul`.

## First run (no data)

`migrate` installs only configuration: school name/logo, classes 6-10, groups, the 27 NCTB subjects with their mark
distribution, the curriculum per class/group, session = current year, sections A, and the standard exams. Add people with
**Students -> Import CSV / Excel** and **Teachers & staff -> Import**. Upload the logo in _School & grading_.

## Academic sessions

The selector (top right) defaults to the **current** session; every list, exam, mark sheet and result is filtered by it.
Past sessions show only when selected (a banner reminds you). A student has one `Enrollment` per session (class, section,
group, roll, 4th subject), so history is kept. _Students -> Promote_ moves a class into the next session (only passed
students pre-selected when an annual exam exists; class Ten becomes passed-out).

## Exams

Created automatically per session: classes 6-9 = Half Yearly + Annual; class 10 = Half Yearly, Pre-Test (Model Test), Test Exam.
_Exams -> Configure_: pass %, own grading scale, per-subject marks-distribution override, combine Bangla/English papers,
component pass on/off, publish. _Random test marks_ fills a whole exam (testing only).

## NCTB rules (all editable)

- Distribution is in _Subject marks setup_ (e.g. Bangla 1st = CQ 50 + Descriptive 20 + MCQ 30; Physics = CQ 40 + Short 10 + MCQ 25 + Practical 25; Accounting = CQ 40 + Fin. statement 20 + Short 10 + MCQ 30; ICT 50; PE / Career 50).
- Pass = total >= 33% **and** each pass-group >= minimum: CQ + short (+ financial statement) are one _written_ group, MCQ and practical are separate. Minimums follow your table (40->14, 50->17, 25->8, 30->10, 70->24); override per subject.
- Bangla 1st+2nd and English 1st+2nd = one 200-mark unit (pass 66). Configurable in _School & grading_.
- Grade/GP from percentage via the editable scale. GPA = sum(GP) / subjects; **4th subject** adds only (GP - 2.00) and is never added to marks. Any F in a counted subject = Failed, GPA 0.00.
- PE and Career are school-based: graded and shown but excluded from GPA/pass-fail (untick "counts in result" to include them).
- Merit: passed students by GPA, then total marks, then roll (class and section merit).

## Mark entry (Excel-like)

_Mark entry -> exam_: one sheet, rows = students, columns = every subject of the class with its components. Cells that do not
apply (other group, other religion's subject, not the student's optional subject) are greyed and disabled. Filter by section/group.
Keyboard: Enter/arrows move, Tab, **A** = absent, Shift+arrows / drag / Shift+click select, Ctrl+D fill down, Ctrl+R fill right,
Del clears, copy/paste TSV from Excel, double-click a column header = full marks, Ctrl+S saves.
Fill tools: choose subject / component / _Full marks, Fixed number, % of full, Random %_ and _empty / all / selected cells_
(e.g. Practical -> Full marks -> empty cells). **Random fill all (test)** fills the entire sheet. Values above the maximum are rejected.

## Results & export

_Results -> exam_: filters, summary, merit, per-student breakdown, **PDF / Excel / CSV**. Excel = one sheet with merit, roll, reg,
ID, name, section, group, every component mark, subject totals, grade/GP, total, GPA, grade, result (no group-wise tabs).

## Cards & certificates

_Cards & certificates_: student ID, staff ID, admit card, registration card, testimonial, transfer certificate, report card -
each for one person, a whole class/section/group, or **blank**. Opens print-ready (Print -> Save as PDF).

## Import

CSV / XLSX / JSON. Download templates from the import page. Accepts the school register headers (ID, Roll, Name, Father Name,
Mother Name, Class, Section, Date of Birth, Phone, Address) plus blood_group, birth_certificate_no, previous_school, sponsor, group,
fourth_subject, etc. Junk dates (0001-01-01) and Excel phone formulas are cleaned; gender is guessed from the name when missing.

## Layout

`school/defaults.py` NCTB catalog - `services/engine.py` result engine - `services/grid.py` mark grid + random fill -
`services/exporter.py` Excel/CSV/PDF - `services/importer.py` - `management/commands/seed_data.py` - `static/school/marks.js` grid.
