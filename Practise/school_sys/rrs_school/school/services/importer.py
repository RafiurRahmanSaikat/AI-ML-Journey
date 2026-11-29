"""CSV / Excel import for students, teachers and staff (+ downloadable blank templates)."""
import csv
import io
import re
from datetime import date, datetime

from django.conf import settings
from django.db import transaction
from openpyxl import Workbook, load_workbook

from ..models import (BLOOD_GROUPS, ClassGroup, Enrollment, Group, SchoolClass, Section, Student, Subject, Teacher,
                      User)

STUDENT_COLUMNS = ["student_id", "name", "name_bn", "gender", "dob", "blood_group", "birth_certificate_no", "religion",
                   "class", "section", "group", "roll", "fourth_subject", "father_name", "father_name_bn",
                   "father_phone", "mother_name", "mother_name_bn", "mother_phone", "guardian_name",
                   "guardian_relation", "mobile", "address", "permanent_address", "previous_school", "sponsor",
                   "admission_date", "registration_no"]
STAFF_COLUMNS = ["name", "type", "designation", "employee_id", "mobile", "email", "address", "blood_group",
                 "qualification", "joining_date", "username"]

ALIASES = {
    "id": "student_id", "studentid": "student_id", "student id": "student_id", "student name": "name",
    "full name": "name", "name (bangla)": "name_bn", "bangla name": "name_bn", "roll no": "roll", "roll no.": "roll",
    "sex": "gender", "date of birth": "dob", "birth date": "dob", "birthdate": "dob", "date_of_birth": "dob",
    "blood": "blood_group", "blood group": "blood_group", "birth certificate": "birth_certificate_no",
    "birth certificate no": "birth_certificate_no", "birth certificate number": "birth_certificate_no",
    "birth_certificate": "birth_certificate_no", "bcn": "birth_certificate_no", "class name": "class",
    "class_name": "class", "section name": "section", "father name": "father_name", "father": "father_name",
    "father name (bangla)": "father_name_bn", "father phone": "father_phone", "mother name": "mother_name",
    "mother": "mother_name", "mother name (bangla)": "mother_name_bn", "mother phone": "mother_phone",
    "phone": "mobile", "phone number": "mobile", "mobile no": "mobile", "contact": "mobile", "guardian": "guardian_name",
    "present address": "address", "previous school name": "previous_school", "last school": "previous_school",
    "sponsors": "sponsor", "sponsor / scholarship": "sponsor", "admission date": "admission_date",
    "reg no": "registration_no", "registration no": "registration_no", "registration no.": "registration_no",
    "reg": "registration_no", "4th subject": "fourth_subject", "optional subject": "fourth_subject",
    "staff type": "type", "kind": "type", "joining date": "joining_date", "employee id": "employee_id",
    "emp id": "employee_id", "email address": "email",
}
CLASS_WORDS = {"six": 6, "vi": 6, "seven": 7, "vii": 7, "eight": 8, "viii": 8, "nine": 9, "ix": 9, "ten": 10, "x": 10}
GROUP_WORDS = {"science": "Science", "sci": "Science", "humanities": "Humanities", "arts": "Humanities",
               "art": "Humanities", "commerce": "Commerce", "business": "Commerce", "business studies": "Commerce"}
FEMALE_TOKENS = {"MST", "BEGUM", "KHANOM", "AKTER", "AKTHER", "AKHTER", "AKTAR", "JANNAT", "JANNATH", "BIBI", "RANI",
                 "SULTANA", "KHATUN", "NESA", "NESSA", "FATEMA", "AYESHA", "AFRIN", "JAHAN", "YASMIN", "KHADIJA"}
MALE_TOKENS = {"MD", "MOHAMMED", "MOHAMMAD", "MUHAMMAD", "AHMED", "AHEMD", "AMHED", "MIAH", "MIA", "MIYA", "UDDIN",
               "ALI", "ISLAM", "RAHMAN", "ROHMAN", "HUSSEN", "HUSEN", "HASAN", "CHOWDHURY"}


def norm_header(h):
    h = re.sub(r"\s+", " ", str(h or "").strip().lower())
    return ALIASES.get(h, h.replace(" ", "_"))


def read_rows(uploaded):
    """CSV / XLSX / JSON upload -> list of dicts with normalised headers."""
    name = uploaded.name.lower()
    if name.endswith((".xlsx", ".xlsm")):
        wb = load_workbook(uploaded, read_only=True, data_only=True)
        it = wb.active.iter_rows(values_only=True)
        headers = [norm_header(h) for h in next(it, [])]
        return [dict(zip(headers, r)) for r in it if any(c not in (None, "") for c in r)]
    raw = uploaded.read()
    for enc in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if name.endswith(".json"):
        import json
        data = json.loads(text)
        data = data.get("data", data.get("results", [data])) if isinstance(data, dict) else data
        return [{norm_header(k): v for k, v in row.items()} for row in data]
    reader = csv.DictReader(io.StringIO(text))
    return [{norm_header(k): v for k, v in row.items() if k is not None} for row in reader
            if any((v or "").strip() for v in row.values() if isinstance(v, str))]


def s(v):
    return re.sub(r"\s+", " ", str(v).strip()) if v not in (None, "") else ""


def clean_phone(v):
    v = s(v).replace('="', "").replace('"', "").replace("=", "")
    if re.fullmatch(r"\d+(\.0+)?", v):
        v = v.split(".")[0]
    v = re.sub(r"[^\d+]", "", v)
    if v and not v.startswith("0") and not v.startswith("+") and len(v) == 10:
        v = "0" + v
    return v[:20]


def parse_date(v, min_year=1980):
    if v in (None, "", "-"):
        return None
    if isinstance(v, datetime):
        d = v.date()
    elif isinstance(v, date):
        d = v
    else:
        d = None
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y", "%d.%m.%Y", "%d %b %Y", "%d-%b-%Y"):
            try:
                d = datetime.strptime(s(v), fmt).date()
                break
            except ValueError:
                continue
    if d is None or d.year < min_year or d > date.today():
        return None  # junk such as 0001-01-01 / 0020-09-08
    return d


def guess_gender(name):
    tokens = set(re.sub(r"[^A-Z ]", " ", name.upper()).split())
    if tokens & FEMALE_TOKENS:
        return "F"
    if tokens & MALE_TOKENS:
        return "M"
    return "F"


def parse_class(v):
    t = s(v).lower().replace("class", "").strip()
    if t.isdigit():
        lvl = int(t)
    else:
        lvl = CLASS_WORDS.get(t)
    return SchoolClass.objects.filter(level=lvl).first() if lvl else SchoolClass.objects.filter(name__iexact=t).first()


def parse_blood(v):
    t = s(v).upper().replace(" ", "")
    return t if t in dict(BLOOD_GROUPS) else ""


def parse_religion(v, name=""):
    t = s(v).capitalize()
    if t in ("Islam", "Hindu", "Buddhist", "Christian"):
        return t
    if t.lower() in ("muslim", "islam"):
        return "Islam"
    if t.lower() in ("hinduism", "sanatan"):
        return "Hindu"
    return ""


@transaction.atomic
def import_students(rows, session, update_existing=True):
    created = updated = 0
    errors, warnings = [], []
    seen_rolls = {}
    for i, r in enumerate(rows, start=2):
        try:
            name = s(r.get("name"))
            if not name:
                raise ValueError("name is required")
            cls = parse_class(r.get("class"))
            if not cls:
                raise ValueError(f"unknown class '{r.get('class')}'")
            section = None
            if s(r.get("section")):
                section, _ = Section.objects.get_or_create(school_class=cls, name=s(r["section"]).upper()[:10])
            group = None
            if s(r.get("group")):
                gname = GROUP_WORDS.get(s(r["group"]).lower(), s(r["group"]).title())
                group = Group.objects.filter(name__iexact=gname).first()
                if not group:
                    raise ValueError(f"unknown group '{r['group']}'")
            fourth = None
            if s(r.get("fourth_subject")):
                fourth = Subject.objects.filter(code=s(r["fourth_subject"])).first() or \
                    Subject.objects.filter(name__iexact=s(r["fourth_subject"])).first()
            roll = None
            if s(r.get("roll")):
                roll = int(float(s(r["roll"])))
            gender = s(r.get("gender"))[:1].upper()
            if gender not in ("M", "F"):
                gender = guess_gender(name)
            dob = parse_date(r.get("dob"))
            if r.get("dob") not in (None, "", "-") and not dob:
                warnings.append({"row": i, "warning": f"{name}: invalid date of birth ignored"})
            data = dict(
                name=name, name_bn=s(r.get("name_bn")), gender=gender, dob=dob, blood_group=parse_blood(r.get("blood_group")),
                birth_certificate_no=s(r.get("birth_certificate_no")), father_name=s(r.get("father_name")),
                father_name_bn=s(r.get("father_name_bn")), father_phone=clean_phone(r.get("father_phone")),
                mother_name=s(r.get("mother_name")), mother_name_bn=s(r.get("mother_name_bn")),
                mother_phone=clean_phone(r.get("mother_phone")), guardian_name=s(r.get("guardian_name")),
                guardian_relation=s(r.get("guardian_relation")), mobile=clean_phone(r.get("mobile")),
                address=s(r.get("address")), permanent_address=s(r.get("permanent_address")),
                previous_school=s(r.get("previous_school")), sponsor=s(r.get("sponsor")),
                admission_date=parse_date(r.get("admission_date"), 1990))
            religion = parse_religion(r.get("religion"))
            if religion:
                data["religion"] = religion
            data = {k: v for k, v in data.items() if v not in ("", None) or k in ("name",)}
            student = None
            if s(r.get("student_id")):
                student = Student.objects.filter(student_id=s(r["student_id"])).first()
            if not student:
                qs = Student.objects.filter(name__iexact=name)
                if data.get("father_name"):
                    qs = qs.filter(father_name__iexact=data["father_name"])
                if data.get("dob"):
                    qs = qs.filter(dob=data["dob"])
                else:
                    qs = qs.filter(enrollments__school_class=cls)
                student = qs.first()
            if student:
                if update_existing:
                    for k, v in data.items():
                        setattr(student, k, v)
                    if s(r.get("registration_no")):
                        student.registration_no = s(r["registration_no"])
                    student.save()
                updated += 1
            else:
                if s(r.get("student_id")):
                    data["student_id"] = s(r["student_id"])
                if s(r.get("registration_no")):
                    data["registration_no"] = s(r["registration_no"])
                student = Student.objects.create(**data)
                created += 1
            enr_defaults = dict(school_class=cls, section=section, group=group, roll=roll)
            if fourth:
                enr_defaults["fourth_subject"] = fourth
            Enrollment.objects.update_or_create(student=student, session=session, defaults=enr_defaults)
            if roll and section:
                key = (cls.id, section.id, roll)
                if key in seen_rolls:
                    warnings.append({"row": i, "warning": f"{name}: roll {roll} also used by row {seen_rolls[key]} ({cls} {section.name})"})
                seen_rolls[key] = i
            if cls.group_settings.filter(is_enabled=True).exists() and not group:
                warnings.append({"row": i, "warning": f"{name}: class {cls.name} has groups but no group given"})
        except Exception as exc:  # row-level report, keep going
            errors.append({"row": i, "error": str(exc)})
    return {"created": created, "updated": updated, "errors": errors, "warnings": warnings}


@transaction.atomic
def import_staff(rows, create_logins=True, default_kind="teacher"):
    created = updated = 0
    errors = []
    for i, r in enumerate(rows, start=2):
        try:
            name = s(r.get("name"))
            if not name:
                raise ValueError("name is required")
            kind = s(r.get("type")).lower() or default_kind
            kind = {"teacher": "teacher", "staff": "staff", "head": "head", "headmaster": "head", "admin": "staff"}.get(kind, default_kind)
            data = dict(name=name, kind=kind, designation=s(r.get("designation")) or "Assistant Teacher",
                        employee_id=s(r.get("employee_id")), mobile=clean_phone(r.get("mobile")), email=s(r.get("email")),
                        address=s(r.get("address")), blood_group=parse_blood(r.get("blood_group")),
                        qualification=s(r.get("qualification")), joining_date=parse_date(r.get("joining_date"), 1970))
            data = {k: v for k, v in data.items() if v not in ("", None)}
            t = Teacher.objects.filter(name__iexact=name).first()
            if t:
                for k, v in data.items():
                    setattr(t, k, v)
                t.save()
                updated += 1
            else:
                t = Teacher.objects.create(**data)
                created += 1
            if create_logins and not t.user_id:
                make_login(t, s(r.get("username")))
        except Exception as exc:
            errors.append({"row": i, "error": str(exc)})
    return {"created": created, "updated": updated, "errors": errors, "warnings": []}


def make_login(teacher, username=""):
    base = re.sub(r"[^a-z0-9._]", "", (username or teacher.name.split()[-1]).lower()) or "user"
    uname, n = base, 1
    while User.objects.filter(username=uname).exists():
        n += 1
        uname = f"{base}{n}"
    role = {"head": "headmaster", "staff": "staff"}.get(teacher.kind, "teacher")
    parts = teacher.name.split()
    u = User.objects.create_user(uname, teacher.email, settings.DEFAULT_PASSWORD, role=role,
                                 first_name=parts[0] if parts else "", last_name=" ".join(parts[1:]))
    teacher.user = u
    teacher.save(update_fields=["user"])
    return u


def template_response(kind, fmt):
    from django.http import HttpResponse
    cols = STUDENT_COLUMNS if kind == "students" else STAFF_COLUMNS
    sample = (["", "Nusrat Jahan", "", "F", "2012-05-20", "O+", "19121234567890123", "Islam", "Nine", "A", "Science", 5, "126",
               "Abdul Karim", "", "01700000000", "Salma Begum", "", "", "", "", "01700000001", "Thanagaon, Cox's Bazar", "",
               "Previous School Name", "", "2026-01-05", ""] if kind == "students" else
              ["Rahim Uddin", "teacher", "Assistant Teacher", "T-001", "01711111111", "rahim@example.com", "Cox's Bazar",
               "B+", "B.Sc, B.Ed", "2024-01-01", "rahim"])
    if fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.append(cols)
        ws.append(sample)
        buf = io.BytesIO()
        wb.save(buf)
        resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = f'attachment; filename="{kind}-import-template.xlsx"'
        return resp
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{kind}-import-template.csv"'
    resp.write("\ufeff")
    w = csv.writer(resp)
    w.writerow(cols)
    w.writerow(sample)
    return resp
