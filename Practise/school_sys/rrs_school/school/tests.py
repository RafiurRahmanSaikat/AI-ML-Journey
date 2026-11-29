import io
from decimal import Decimal

from django.test import Client, TestCase
from openpyxl import load_workbook

from .models import (AcademicSession, Enrollment, Exam, Group, Mark, SchoolClass, SchoolConfig, Section, Student,
                     Subject, User)
from .services import bootstrap, imports
from .services.marks import save_entries
from .services.result_engine import compute_exam_results, grade_for_percent


def make_student(level=10, group="Science", religion="Islam", fourth=None, roll=1):
    cls = SchoolClass.objects.get(level=level)
    s = Student.objects.create(name=f"S{level}{roll}", religion=religion)
    return Enrollment.objects.create(
        student=s, session=AcademicSession.current(), school_class=cls, section=Section.objects.get(school_class=cls, name="A"),
        group=Group.objects.get(name=group) if cls.has_groups else None, roll=roll,
        fourth_subject=Subject.objects.get(code=fourth) if fourth else None)


def fill(exam, enr, ratio=1.0, overrides=None):
    """Give a student `ratio` of full marks in every applicable subject; overrides = {code: {comp: value}}."""
    from .services.marks import allowed_subjects
    entries = []
    for sid, subj in allowed_subjects(exam)[enr.id].items():
        vals = {c["key"]: round(c["max"] * ratio) for c in subj.components}
        vals.update((overrides or {}).get(subj.code, {}))
        entries.append({"enrollment": enr.id, "subject": sid, "values": vals})
    return save_entries(exam, entries)


class ResultRules(TestCase):
    def setUp(self):
        self.exam = Exam.objects.get(school_class__level=10, name="Half Yearly", session=AcademicSession.current())

    def result(self, enr):
        res, _ = compute_exam_results(self.exam)
        return next(r for r in res if r["enrollment"].id == enr.id)

    def test_default_structure_and_exam_plan(self):
        self.assertEqual(Subject.objects.count(), 27)
        names = lambda lvl: set(Exam.objects.filter(school_class__level=lvl, session=AcademicSession.current()).values_list("name", flat=True))
        self.assertEqual(names(8), {"Half Yearly", "Annual"})
        self.assertEqual(names(10), {"Half Yearly", "Pre-Test (Model)", "Test Exam"})

    def test_science_student_has_eleven_subjects_and_groups_hide_others(self):
        e = make_student(group="Science")
        fill(self.exam, e)
        r = self.result(e)
        codes = [row["code"] for row in r["rows"]]
        self.assertEqual(sorted(codes), sorted(["101", "102", "107", "108", "109", "154", "111", "136", "137", "138", "150"]))
        self.assertEqual(r["status"], "Passed")
        self.assertEqual(r["gpa"], 5.0)

    def test_fourth_subject_bonus_not_in_total(self):
        e = make_student(fourth="126")
        fill(self.exam, e, ratio=0.6)       # 60% -> A- (3.5) in all 9 units; 4th A- -> bonus 1.5
        r = self.result(e)
        self.assertEqual(r["status"], "Passed")
        self.assertEqual(r["gpa"], round((3.5 * 9 + 1.5) / 9, 2))
        self.assertEqual(r["full"], 1050)       # 4th (100) not in full marks
        self.assertEqual(r["fourth_total"], 60)

    def test_failed_fourth_subject_does_not_fail_student(self):
        e = make_student(fourth="126")
        fill(self.exam, e, ratio=0.8, overrides={"126": {"cq": 0, "short": 0, "mcq": 0, "practical": 0}})
        r = self.result(e)
        self.assertEqual(r["status"], "Passed")
        self.assertEqual(r["gpa"], 5.0)

    def test_combined_bangla_pass_66_of_200(self):
        e = make_student()
        # Bangla total 66 (written 47 + mcq 19?) -> 66 passes only if components pass: written 70 split, MCQ 20
        fill(self.exam, e, ratio=0.9, overrides={
            "101": {"cq": 20, "short": 8, "mcq": 10}, "102": {"cq": 18, "mcq": 10}})   # 66 total, mcq 20, written 46
        r = self.result(e)
        self.assertEqual(sum(row["total"] for row in r["rows"] if row["code"] in ("101", "102")), 66)
        # written combined needs ceil(140*.33)=47 -> 46 fails the component rule
        self.assertIn("Bangla 1st Paper + Bangla 2nd Paper", r["failed"])
        self.assertEqual(r["status"], "Failed")
        fill(self.exam, e, ratio=0.9, overrides={"101": {"cq": 21, "short": 8, "mcq": 10}, "102": {"cq": 18, "mcq": 10}})  # 67
        self.assertEqual(self.result(e)["status"], "Passed")

    def test_component_must_pass_separately(self):
        e = make_student()
        fill(self.exam, e, ratio=1.0, overrides={"109": {"cq": 50, "short": 20, "mcq": 5}})   # 75 total but MCQ 5 < 10
        r = self.result(e)
        self.assertEqual(r["status"], "Failed")
        self.assertEqual(r["failed"], ["Mathematics"])
        cfg = SchoolConfig.get(); cfg.require_component_pass = False; cfg.save()
        self.assertEqual(self.result(e)["status"], "Passed")

    def test_absent_fails_and_missing_is_incomplete(self):
        e = make_student(roll=2)
        res = self.result(e)
        self.assertEqual(res["status"], "Incomplete")           # nothing entered yet
        fill(self.exam, e)
        mark = Mark.objects.get(enrollment=e, exam=self.exam, subject__code="109")
        mark.absent = True
        mark.save()
        self.assertEqual(self.result(e)["status"], "Failed")

    def test_custom_pass_mark_40(self):
        e = make_student()
        fill(self.exam, e, ratio=0.36)
        self.assertEqual(self.result(e)["status"], "Passed")     # 36% >= 33
        self.exam.pass_mark = 40
        self.exam.save()
        self.assertEqual(self.result(e)["status"], "Failed")
        self.assertEqual(grade_for_percent(45, SchoolConfig.get().grading_scale, 40), ("C", 2.0))

    def test_merit_order(self):
        a, b = make_student(roll=1), make_student(roll=2)
        fill(self.exam, a, 0.7)
        fill(self.exam, b, 0.9)
        self.assertEqual(self.result(b)["merit_class"], 1)
        self.assertEqual(self.result(a)["merit_class"], 2)

    def test_marks_validation_and_blank_deletes(self):
        e = make_student()
        subj = Subject.objects.get(code="109")
        out = save_entries(self.exam, [{"enrollment": e.id, "subject": subj.id, "values": {"cq": 51}}])
        self.assertEqual(len(out["errors"]), 1)
        out = save_entries(self.exam, [{"enrollment": e.id, "subject": Subject.objects.get(code="126").id, "values": {"cq": 5}}])
        self.assertIn("does not apply", out["errors"][0]["error"])       # Science student, not 4th-subject 126
        save_entries(self.exam, [{"enrollment": e.id, "subject": subj.id, "values": {"cq": 10}}])
        save_entries(self.exam, [{"enrollment": e.id, "subject": subj.id, "values": {"cq": ""}}])
        self.assertFalse(Mark.objects.filter(enrollment=e, subject=subj).exists())


class Importing(TestCase):
    def test_messy_register(self):
        with open("sample_data/students_sample.csv", "rb") as f:
            rows = imports.read_rows(f)
        rep = imports.import_students(rows)
        self.assertEqual(rep["errors"], [])
        self.assertEqual(rep["created"], 17)
        s = Student.objects.get(name="KAZI TANJINA BEGUM")
        self.assertEqual(s.phone, "01715860598")                      # ="..." wrapper stripped
        self.assertEqual(Student.objects.get(name="TANIA AKTHER").dob, None)   # 0001-01-01 dropped
        self.assertEqual(Student.objects.get(name="MD TAHMID MIAH").mother_name, "MST NAZMA BEGUM")
        self.assertEqual(Student.objects.get(name="MD IMAD ALI").phone, "01321683940")
        rolls = list(Enrollment.objects.filter(school_class__level=10, section__name="B").values_list("roll", flat=True))
        self.assertEqual(len(rolls), len(set(rolls)))                 # duplicate rolls 99 / 105 were resolved
        self.assertTrue(any("already used" in w["message"] for w in rep["warnings"]))
        self.assertEqual(Enrollment.objects.get(student__name="NUSRAT JANNAT").school_class.name, "Six")
        # re-import updates instead of duplicating
        with open("sample_data/students_sample.csv", "rb") as f:
            again = imports.import_students(imports.read_rows(f))
        self.assertEqual(again["created"], 0)

    def test_only_current_session_by_default(self):
        bootstrap.create_session("2025")
        imports.import_students([{"name": "A", "class": "Seven", "father name": "B"}])
        self.assertEqual(Enrollment.objects.filter(session__name="2025").count(), 0)
        self.assertTrue(AcademicSession.current().is_current)


class Pages(TestCase):
    def setUp(self):
        User.objects.create_superuser("admin", password="password123", role="super_admin")
        self.c = Client()
        self.c.login(username="admin", password="password123")

    def test_excel_is_one_sheet_with_all_marks(self):
        e = make_student()
        exam = Exam.objects.get(school_class__level=10, name="Half Yearly")
        fill(exam, e, 0.8)
        r = self.c.get(f"/results/{exam.id}/export/xlsx/")
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(len(wb.sheetnames), 1)
        ws = wb.active
        header = [c.value for c in ws[5]] + [c.value for c in ws[6]]
        for needle in ("Merit (Class)", "Roll", "Reg. No", "Name", "GPA", "Total Marks"):
            self.assertIn(needle, header)
        self.assertEqual(ws.cell(7, 7).value, e.student.name)

    def test_marks_grid_save_roundtrip(self):
        e = make_student()
        exam = Exam.objects.get(school_class__level=10, name="Half Yearly")
        data = self.c.get(f"/exams/{exam.id}/marks/data/").json()
        self.assertEqual(len(data["students"]), 1)
        sid = next(s["id"] for s in data["subjects"] if s["code"] == "109")
        import json
        r = self.c.post(f"/exams/{exam.id}/marks/save/", json.dumps({"entries": [
            {"enrollment": e.id, "subject": sid, "values": {"cq": 50, "short": 20, "mcq": 30}}]}), content_type="application/json")
        self.assertEqual(r.json()["saved"], 1)

    def test_marks_sheet_roundtrip_import(self):
        e = make_student()
        exam = Exam.objects.get(school_class__level=10, name="Half Yearly")
        fill(exam, e, 0.6)
        sheet = self.c.get(f"/exams/{exam.id}/marks/sheet/")
        Mark.objects.filter(exam=exam).delete()
        from django.core.files.uploadedfile import SimpleUploadedFile
        up = SimpleUploadedFile("m.xlsx", sheet.content)
        rep = imports.import_marks(imports.read_rows(up), exam)
        self.assertEqual(rep["errors"], [])
        self.assertEqual(Mark.objects.filter(exam=exam, enrollment=e).count(), 11)

    def test_past_session_hidden_by_default(self):
        past = bootstrap.create_session("2020")
        e = make_student()
        Enrollment.objects.create(student=Student.objects.create(name="OLD"), session=past, school_class=e.school_class)
        self.assertNotContains(self.c.get("/students/"), "OLD")
        self.c.post("/session/switch/", {"session": past.id})
        self.assertContains(self.c.get("/students/"), "OLD")
        self.c.get("/session/current/")
        self.assertNotContains(self.c.get("/students/"), "OLD")


class EmptySchool(TestCase):
    """A brand-new school (only logo/name + default structure) must render every page and export."""
    def test_every_page_with_no_data(self):
        User.objects.create_superuser("admin", password="password123", role="super_admin")
        c = Client()
        c.login(username="admin", password="password123")
        exam = Exam.objects.filter(school_class__level=9).first()
        urls = ["/", "/students/", "/students/import/", "/staff/", "/staff/import/", "/academics/", "/subjects/",
                "/sessions/", "/exams/", "/results/", "/cards/", "/settings/", f"/exams/{exam.id}/marks/",
                f"/exams/{exam.id}/marks/data/", f"/exams/{exam.id}/marks/sheet/", f"/results/{exam.id}/",
                f"/results/{exam.id}/export/xlsx/", f"/results/{exam.id}/export/csv/", f"/results/{exam.id}/export/pdf/"]
        urls += [f"/cards/print/{k}/?mode=blank" for k in ("id-card", "staff-id", "admit-card", "registration",
                 "testimonial", "transfer", "result-card", "report-card")]
        for u in urls:
            self.assertEqual(c.get(u).status_code, 200, u)

    def test_settings_pass_mark_and_scale_save(self):
        User.objects.create_superuser("admin", password="password123", role="super_admin")
        c = Client()
        c.login(username="admin", password="password123")
        cfg = SchoolConfig.get()
        data = {"name": cfg.name, "ein": cfg.ein, "estd": cfg.estd, "location": cfg.location, "headmaster_name": cfg.headmaster_name,
                "pass_percent": 40, "require_component_pass": "on", "fourth_subject_threshold": "2", "student_id_pattern": "RRS{Year}{ID:04d}",
                "gs_min": ["80", "40", "0"], "gs_max": ["100", "79", "39"], "gs_grade": ["A+", "C", "F"], "gs_gp": ["5", "2", "0"]}
        r = c.post("/settings/", data)
        self.assertEqual(r.status_code, 302)
        cfg.refresh_from_db()
        self.assertEqual(cfg.pass_percent, 40)
        self.assertEqual(len(cfg.grading_scale), 3)
