"""Tolerant CSV / Excel importers. Messy real-world registers (Excel ="017..." phone wrappers, 0001-01-01 dates,
class written as SIX / Ten / 8 ...) are cleaned and reported row by row instead of failing the whole file."""
import csv
import io
import re
from datetime import date, datetime

from django.contrib.auth import get_user_model
from django.db import transaction
from openpyxl import load_workbook

from ..constants import COMP_KEYS
from ..models import (AcademicSession, Enrollment, Group, SchoolClass, Section, Staff, Student, Subject)
from .marks import allowed_subjects, exam_enrollments, save_entries

User = get_user_model()
DEFAULT_PASSWORD = "password123"

STUDENT_ALIASES = {
    "id": "student_id", "student id": "student_id", "student_id": "student_id",
    "roll": "roll", "roll no": "roll", "roll no.": "roll", "roll_no": "roll", "roll number": "roll",
    "name": "name", "student name": "name", "full name": "name", "student": "name",
    "name (bangla)": "name_bn", "name bangla": "name_bn", "bangla name": "name_bn", "name_bn": "name_bn",
    "gender": "gender", "sex": "gender",
    "date of birth": "dob", "dob": "dob", "birth date": "dob", "birthdate": "dob", "date_of_birth": "dob",
    "religion": "religion", "blood group": "blood_group", "blood": "blood_group", "blood_group": "blood_group",
    "birth certificate no": "birth_certificate_no", "birth certificate number": "birth_certificate_no",
    "birth certificate": "birth_certificate_no", "birth reg no": "birth_certificate_no",
    "birth_certificate_no": "birth_certificate_no", "bc no": "birth_certificate_no",
    "phone": "phone", "mobile": "phone", "phone number": "phone", "contact": "phone", "mobile no": "phone",
    "email": "email",
    "address": "present_address", "present address": "present_address", "present_address": "present_address",
    "permanent address": "permanent_address", "permanent_address": "permanent_address", "village": "present_address",
    "father name": "father_name", "father": "father_name", "father_name": "father_name",
    "father name (bangla)": "father_name_bn", "father_name_bn": "father_name_bn",
    "father phone": "father_phone", "father_phone": "father_phone",
    "father occupation": "father_occupation", "father_occupation": "father_occupation",
    "mother name": "mother_name", "mother": "mother_name", "mother_name": "mother_name",
    "mother name (bangla)": "mother_name_bn", "mother_name_bn": "mother_name_bn",
    "mother phone": "mother_phone", "mother_phone": "mother_phone",
    "mother occupation": "mother_occupation", "mother_occupation": "mother_occupation",
    "guardian": "guardian_name", "guardian name": "guardian_name", "guardian_name": "guardian_name",
    "guardian relation": "guardian_relation", "guardian_relation": "guardian_relation",
    "guardian phone": "guardian_phone", "guardian_phone": "guardian_phone",
    "admission date": "admission_date", "admission_date": "admission_date",
    "previous school": "previous_school", "previous_school": "previous_school",
    "previous class": "previous_class", "previous_class": "previous_class",
    "sponsor": "sponsor", "sponsors": "sponsor", "sponsor / scholarship": "sponsor",
    "registration no": "registration_no", "registration no.": "registration_no", "reg no": "registration_no",
    "registration": "registration_no", "registration_no": "registration_no",
    "class": "class", "class name": "class", "class_name": "class",
    "section": "section", "group": "group", "session": "session",
    "4th subject": "fourth_subject", "fourth subject": "fourth_subject", "fourth_subject": "fourth_subject",
}

STAFF_ALIASES = {
    "name": "name", "staff name": "name", "teacher name": "name", "full name": "name",
    "name (bangla)": "name_bn", "name_bn": "name_bn", "bangla name": "name_bn",
    "designation": "designation", "post": "designation", "position": "designation",
    "type": "kind", "kind": "kind", "category": "kind",
    "subject": "subject_area", "subject area": "subject_area", "subject_area": "subject_area",
    "employee id": "employee_id", "employee_id": "employee_id", "id": "employee_id",
    "gender": "gender", "sex": "gender", "date of birth": "dob", "dob": "dob",
    "blood group": "blood_group", "blood_group": "blood_group", "nid": "nid",
    "mobile": "mobile", "phone": "mobile", "phone number": "mobile", "email": "email",
    "address": "address", "joining date": "joining_date", "joining_date": "joining_date",
    "qualification": "qualification", "username": "username",
}


# ---------------------------------------------------------------------- reading
def _norm_header(h):
    return re.sub(r"\s+", " ", str(h or "").strip().lower().replace("\ufeff", ""))


def read_rows(uploaded):
    """List of {header: value} from CSV / XLSX. Headers are lower-cased and whitespace-collapsed."""
    name = (getattr(uploaded, "name", "") or "").lower()
    if name.endswith((".xlsx", ".xlsm")):
        wb = load_workbook(uploaded, read_only=True, data_only=True)
        ws = wb.active
        it = ws.iter_rows(values_only=True)
        headers = [_norm_header(h) for h in next(it, [])]
        return [dict(zip(headers, r)) for r in it if any(c not in (None, "") for c in r)]
    raw = uploaded.read()
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    rows = list(reader)
    if not rows:
        return []
    headers = [_norm_header(h) for h in rows[0]]
    return [dict(zip(headers, r)) for r in rows[1:] if any((c or "").strip() for c in r)]


def _map_row(row, aliases):
    out = {}
    for k, v in row.items():
        key = aliases.get(k)
        if key and key not in out:
            out[key] = v
    return out


# ---------------------------------------------------------------------- cleaners
def clean_text(v):
    if v is None:
        return ""
    s = re.sub(r"\s+", " ", str(v)).strip()
    return "" if s in ("-", "--", "N/A", "n/a", "NA", "None", "null") else s


def clean_person(v):
    """Strip junk such as 'MD KAYES AHMED  Session :  MST NAZMA BEGUM' (copy/paste artefacts)."""
    s = clean_text(v)
    if re.search(r"session\s*:", s, re.I):
        s = re.split(r"session\s*:", s, flags=re.I)[-1].strip()
    return s


def clean_phone(v):
    s = clean_text(v)
    if not s:
        return "", None
    digits = re.sub(r"\D", "", s)          # handles ="017..." wrappers and 01321-683940
    if len(digits) == 10 and digits.startswith("1"):
        digits = "0" + digits
    warn = None if (len(digits) == 11 and digits.startswith("01")) else f"phone '{s}' looks invalid"
    return digits, warn


def clean_date(v, earliest=1950):
    """Return (date|None, warning|None). Dates like 0001-01-01 / '-' are treated as missing."""
    if v in (None, ""):
        return None, None
    if isinstance(v, datetime):
        d = v.date()
    elif isinstance(v, date):
        d = v
    else:
        s = clean_text(v)
        if not s:
            return None, None
        d = None
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%m/%d/%Y", "%Y/%m/%d"):
            try:
                d = datetime.strptime(s, fmt).date()
                break
            except ValueError:
                continue
        if d is None:
            return None, f"date '{s}' not understood"
    if d.year < earliest or d.year > date.today().year + 1:
        return None, f"date '{d.isoformat()}' is not realistic - left blank"
    return d, None


CLASS_WORDS = {"six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10,
               "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}


def resolve_class(v):
    s = clean_text(v).lower()
    s = re.sub(r"^class\s*", "", s).strip(" .")
    if not s:
        return None
    level = CLASS_WORDS.get(s)
    if level is None:
        m = re.match(r"(\d+)", s)
        level = int(m.group(1)) if m else None
    qs = SchoolClass.objects.all()
    return qs.filter(level=level).first() if level else qs.filter(name__iexact=s).first()


def clean_gender(v):
    s = clean_text(v).lower()
    if s in ("m", "male", "boy", "ছেলে", "পুরুষ"):
        return "M"
    if s in ("f", "female", "girl", "মেয়ে", "মহিলা"):
        return "F"
    return ""


def clean_religion(v):
    s = clean_text(v).lower()
    for name in ("Islam", "Hindu", "Buddhist", "Christian"):
        if s.startswith(name.lower()[:4]):
            return name
    if s in ("muslim", "islam"):
        return "Islam"
    if s == "buddhism":
        return "Buddhist"
    if s in ("christianity", "christian"):
        return "Christian"
    return "Islam" if not s else clean_text(v).title()


# ---------------------------------------------------------------------- students
def _next_free_roll(session, cls, section, start=1):
    used = set(Enrollment.objects.filter(session=session, school_class=cls, section=section)
               .values_list("roll", flat=True))
    r = start
    while r in used:
        r += 1
    return r


def import_students(rows, session=None, default_group=None, default_section=None):
    session = session or AcademicSession.current()
    report = {"created": 0, "updated": 0, "skipped": 0, "warnings": [], "errors": []}
    groups = {g.name.lower(): g for g in Group.objects.all()}

    for i, raw in enumerate(rows, start=2):
        r = _map_row(raw, STUDENT_ALIASES)
        name = clean_person(r.get("name"))
        if not name:
            report["skipped"] += 1
            report["errors"].append({"row": i, "message": "No student name - row skipped"})
            continue
        warns = []
        try:
            with transaction.atomic():
                cls = resolve_class(r.get("class"))
                if not cls:
                    raise ValueError(f"Class '{clean_text(r.get('class'))}' not found (use Six, Seven, ... Ten)")
                sec_name = clean_text(r.get("section")).upper()[:10] or (default_section or "")
                section = Section.objects.get_or_create(school_class=cls, name=sec_name)[0] if sec_name else None

                group = None
                gname = clean_text(r.get("group")).lower()
                if gname:
                    group = groups.get(gname)
                    if not group:
                        warns.append(f"group '{gname}' not found")
                elif cls.has_groups and default_group:
                    group = default_group
                if cls.has_groups and not group:
                    warns.append("class has groups but no group set - assign Science/Arts/Commerce later")
                if group and not cls.has_groups:
                    group = None

                phone, w = clean_phone(r.get("phone"))
                warns += [w] if w else []
                fphone, w = clean_phone(r.get("father_phone"))
                warns += [w] if w else []
                mphone, w = clean_phone(r.get("mother_phone"))
                warns += [w] if w else []
                gphone, w = clean_phone(r.get("guardian_phone"))
                warns += [w] if w else []
                dob, w = clean_date(r.get("dob"))
                warns += [w] if w else []
                adm, w = clean_date(r.get("admission_date"), earliest=2000)
                warns += [w] if w else []

                data = {
                    "name": name, "name_bn": clean_text(r.get("name_bn")),
                    "gender": clean_gender(r.get("gender")), "dob": dob,
                    "religion": clean_religion(r.get("religion")),
                    "blood_group": clean_text(r.get("blood_group")).upper().replace(" ", ""),
                    "birth_certificate_no": re.sub(r"\D", "", clean_text(r.get("birth_certificate_no"))),
                    "phone": phone, "email": clean_text(r.get("email")),
                    "present_address": clean_text(r.get("present_address")),
                    "permanent_address": clean_text(r.get("permanent_address")),
                    "father_name": clean_person(r.get("father_name")), "father_name_bn": clean_text(r.get("father_name_bn")),
                    "father_phone": fphone, "father_occupation": clean_text(r.get("father_occupation")),
                    "mother_name": clean_person(r.get("mother_name")), "mother_name_bn": clean_text(r.get("mother_name_bn")),
                    "mother_phone": mphone, "mother_occupation": clean_text(r.get("mother_occupation")),
                    "guardian_name": clean_text(r.get("guardian_name")), "guardian_relation": clean_text(r.get("guardian_relation")),
                    "guardian_phone": gphone, "admission_date": adm,
                    "previous_school": clean_text(r.get("previous_school")), "previous_class": clean_text(r.get("previous_class")),
                    "sponsor": clean_text(r.get("sponsor")), "registration_no": clean_text(r.get("registration_no")),
                }
                data = {k: v for k, v in data.items() if v not in ("", None)}   # never blank out existing data

                student = None
                sid = clean_text(r.get("student_id"))
                if sid:
                    student = Student.objects.filter(student_id=sid).first()
                if not student and data.get("registration_no"):
                    student = Student.objects.filter(registration_no=data["registration_no"]).first()
                if not student:
                    q = Student.objects.filter(name__iexact=name)
                    if data.get("father_name"):
                        q = q.filter(father_name__iexact=data["father_name"])
                    if data.get("mother_name"):
                        q = q.filter(mother_name__iexact=data["mother_name"])
                    if data.get("dob"):
                        q = q.filter(dob=data["dob"])
                    # only treat as the same person when we have something besides the name to compare
                    if q.exists() and (data.get("father_name") or data.get("mother_name") or data.get("dob")):
                        student = q.first()

                if not student:
                    # same name already placed in this class this session (re-importing a thin row)
                    same = Enrollment.objects.filter(session=session, school_class=cls, student__name__iexact=name).first()
                    if same:
                        student = same.student
                if student:
                    for k, v in data.items():
                        setattr(student, k, v)
                    student.save()
                    action = "updated"
                else:
                    kwargs = dict(data)
                    if sid:
                        kwargs["student_id"] = sid
                    student = Student.objects.create(**kwargs)
                    action = "created"

                roll = None
                if clean_text(r.get("roll")):
                    try:
                        roll = int(float(clean_text(r.get("roll"))))
                    except ValueError:
                        warns.append(f"roll '{r.get('roll')}' is not a number")
                enr = Enrollment.objects.filter(student=student, session=session).first()
                taken = Enrollment.objects.filter(session=session, school_class=cls, section=section, roll=roll)
                if enr:
                    taken = taken.exclude(pk=enr.pk)
                if roll is not None and taken.exists():
                    new_roll = _next_free_roll(session, cls, section, roll + 1)
                    warns.append(f"roll {roll} already used in {cls}-{sec_name or '-'}; assigned {new_roll}")
                    roll = new_roll
                if roll is None and not enr:
                    roll = _next_free_roll(session, cls, section)
                fourth = None
                if clean_text(r.get("fourth_subject")):
                    fourth = Subject.objects.filter(code=clean_text(r.get("fourth_subject"))).first()
                if enr:
                    enr.school_class, enr.section, enr.group = cls, section, group
                    if roll is not None:
                        enr.roll = roll
                    if fourth:
                        enr.fourth_subject = fourth
                    enr.is_active = True
                    enr.save()
                else:
                    Enrollment.objects.create(student=student, session=session, school_class=cls, section=section,
                                              group=group, roll=roll, fourth_subject=fourth)
                report[action] += 1
        except Exception as exc:   # row level: report and carry on
            report["errors"].append({"row": i, "message": f"{name}: {exc}"})
            continue
        for w in warns:
            report["warnings"].append({"row": i, "message": f"{name}: {w}"})
    return report


# ---------------------------------------------------------------------- staff
KIND_WORDS = {"head": "head", "head master": "head", "headmaster": "head", "head teacher": "head",
              "teacher": "teacher", "assistant teacher": "teacher", "office": "office", "operator": "office",
              "clerk": "office", "other": "other", "peon": "other", "guard": "other", "cleaner": "other"}


def _unique_username(base):
    base = re.sub(r"[^a-z0-9]", "", base.lower())[:20] or "user"
    u, n = base, 1
    while User.objects.filter(username=u).exists():
        n += 1
        u = f"{base}{n}"
    return u


def import_staff(rows, create_users=True, password=DEFAULT_PASSWORD):
    report = {"created": 0, "updated": 0, "skipped": 0, "warnings": [], "errors": []}
    for i, raw in enumerate(rows, start=2):
        r = _map_row(raw, STAFF_ALIASES)
        name = clean_text(r.get("name"))
        if not name:
            report["skipped"] += 1
            report["errors"].append({"row": i, "message": "No name - row skipped"})
            continue
        try:
            with transaction.atomic():
                designation = clean_text(r.get("designation")) or "Assistant Teacher"
                kind_raw = (clean_text(r.get("kind")) or designation).lower()
                kind = next((v for k, v in KIND_WORDS.items() if k in kind_raw), "teacher")
                dob, w1 = clean_date(r.get("dob"), 1940)
                jd, w2 = clean_date(r.get("joining_date"), 1980)
                mobile, w3 = clean_phone(r.get("mobile"))
                data = {"name": name, "name_bn": clean_text(r.get("name_bn")), "designation": designation,
                        "kind": kind, "subject_area": clean_text(r.get("subject_area")),
                        "employee_id": clean_text(r.get("employee_id")), "gender": clean_gender(r.get("gender")),
                        "dob": dob, "joining_date": jd, "blood_group": clean_text(r.get("blood_group")).upper(),
                        "nid": re.sub(r"\D", "", clean_text(r.get("nid"))), "mobile": mobile,
                        "email": clean_text(r.get("email")), "address": clean_text(r.get("address")),
                        "qualification": clean_text(r.get("qualification"))}
                data = {k: v for k, v in data.items() if v not in ("", None)}
                staff = Staff.objects.filter(name__iexact=name).first()
                if staff:
                    for k, v in data.items():
                        setattr(staff, k, v)
                    staff.save()
                    report["updated"] += 1
                else:
                    staff = Staff.objects.create(**data)
                    report["created"] += 1
                if create_users and not staff.user_id:
                    role = {"head": "headmaster", "office": "staff"}.get(staff.kind, "teacher")
                    uname = clean_text(r.get("username")) or _unique_username(name.split()[-1] if len(name.split()) > 1 else name)
                    if User.objects.filter(username=uname).exists():
                        uname = _unique_username(uname)
                    u = User.objects.create_user(username=uname, password=password, first_name=name[:150], role=role,
                                                 is_staff=role == "headmaster")
                    staff.user = u
                    staff.save(update_fields=["user"])
                for w in (w1, w2, w3):
                    if w:
                        report["warnings"].append({"row": i, "message": f"{name}: {w}"})
        except Exception as exc:
            report["errors"].append({"row": i, "message": f"{name}: {exc}"})
    return report


# ---------------------------------------------------------------------- marks
def import_marks(rows, exam, user=None):
    """Two layouts are understood:
    * wide (what 'Download sheet' produces):  student_id | roll | <code> <component> ...  e.g. '109 cq'
    * long: student_id | subject_code | cq | short | mcq | practical | ca | proj | absent
    Blank cells are left unchanged; 'A'/'AB'/'absent' marks the subject absent."""
    enrollments = exam_enrollments(exam)
    by_sid = {e.student.student_id.lower(): e for e in enrollments}
    by_roll = {}
    for e in enrollments:
        by_roll.setdefault(e.roll, []).append(e)
    subj_by_code = {s.code: s for s in Subject.objects.all()}
    report = {"saved": 0, "errors": [], "warnings": []}
    entries = []

    def find(row):
        sid = clean_text(row.get("student_id") or row.get("id") or row.get("student id")).lower()
        if sid and sid in by_sid:
            return by_sid[sid]
        roll = clean_text(row.get("roll") or row.get("roll no"))
        if roll:
            try:
                cands = by_roll.get(int(float(roll)), [])
            except ValueError:
                return None
            sec = clean_text(row.get("section")).upper()
            if sec:
                cands = [c for c in cands if c.section and c.section.name.upper() == sec]
            return cands[0] if len(cands) == 1 or (cands and not sec) else None
        return None

    is_absent = lambda v: clean_text(v).lower() in ("a", "ab", "abs", "absent")

    for i, row in enumerate(rows, start=2):
        if not clean_text(row.get("student_id") or row.get("id") or row.get("student id")) and not clean_text(row.get("roll") or row.get("roll no")):
            continue            # e.g. the "max marks" helper row of the downloaded sheet
        enr = find(row)
        if not enr:
            report["errors"].append({"row": i, "message": "Student not found in this exam's class (check student_id / roll)"})
            continue
        if "subject_code" in row or "subject code" in row:
            code = clean_text(row.get("subject_code") or row.get("subject code"))
            subj = subj_by_code.get(code)
            if not subj:
                report["errors"].append({"row": i, "message": f"Unknown subject code '{code}'"})
                continue
            absent = is_absent(row.get("absent"))
            vals = {k: row[k] for k in COMP_KEYS if k in row and clean_text(row[k]) != ""}
            entries.append({"enrollment": enr.id, "subject": subj.id, "values": vals, "absent": absent})
        else:
            per_subject = {}
            for header, val in row.items():
                m = re.match(r"^(\d{3})\s+(\w+)$", header or "")
                if not m or m.group(2) not in COMP_KEYS + ["total"]:
                    continue
                if m.group(2) == "total" or clean_text(val) == "":
                    continue
                per_subject.setdefault(m.group(1), {})[m.group(2)] = val
            for code, vals in per_subject.items():
                subj = subj_by_code.get(code)
                if not subj:
                    continue
                absent = any(is_absent(v) for v in vals.values())
                if absent:
                    vals = {}
                entries.append({"enrollment": enr.id, "subject": subj.id, "values": vals, "absent": absent})

    allowed = allowed_subjects(exam, enrollments)
    applicable = [e for e in entries if e["subject"] in allowed.get(e["enrollment"], {})]
    skipped = len(entries) - len(applicable)
    if skipped:
        report["warnings"].append({"row": "-", "message": f"{skipped} cell group(s) ignored: subject not applicable to that student"})
    result = save_entries(exam, applicable, user=user, partial=True)
    report["saved"] = result["saved"]
    for err in result["errors"]:
        report["errors"].append({"row": "-", "message": err["error"]})
    return report
