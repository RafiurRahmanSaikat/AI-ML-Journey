"""Complete demo data for testing: users, staff, ~100 students with full details, two sessions, exams and marks.

All logins use the password  password123.
"""
import random
from datetime import date

from django.contrib.auth import get_user_model
from django.db import transaction

from ..constants import COMP_KEYS
from ..models import (AcademicSession, Enrollment, Exam, Group, Mark, SchoolClass, SchoolConfig, Section, Staff,
                      Student, Subject)
from . import bootstrap
from .marks import exam_enrollments
from .result_engine import class_subjects_for, subjects_for_enrollment

User = get_user_model()
PASSWORD = "password123"

STAFF = [  # name, designation, kind, subject, gender, username
    ("Md. Shahjahan Khan", "Head Master", "head", "", "M", "shahjahan"),
    ("Taohidul Islam", "Computer Operator & Office Assistant", "office", "ICT", "M", "taohidul"),
    ("Ajkar Uddin Sikdar", "Assistant Teacher", "teacher", "Islamic Studies", "M", "ajkar"),
    ("Md. Khalis Miah", "Assistant Teacher", "teacher", "English", "M", "khalis"),
    ("Mitun Debnath", "Assistant Teacher", "teacher", "Math", "M", "mitun"),
    ("Suma Begum", "Assistant Teacher", "teacher", "Bangla", "F", "suma"),
    ("Md. Maynul Islam", "Assistant Teacher", "teacher", "", "M", "maynul"),
    ("Nusrot Jahan Mohim", "Assistant Teacher", "teacher", "", "F", "nusrot"),
    ("Rujyna Akther", "Assistant Teacher", "teacher", "", "F", "rujyna"),
    ("Rafiur Rahman Saikat", "Assistant Teacher", "teacher", "", "M", "rafiur"),
]

GIRLS = ["Nusrat Jannat", "Tahmina Akter", "Samira Yasmin", "Maria Jannat", "Anisa Begum", "Sadia Farjana", "Fahmida Akter",
         "Khadija Tuj Johura", "Jannatul Ferdous", "Marjana Begum", "Sanjida Akter", "Rumi Begum", "Mahira Begum",
         "Nadira Begum", "Israt Jahan", "Sumaiya Akther", "Tanjina Begum", "Ayesha Siddika", "Lamia Sultana",
         "Maisha Khanom", "Zarin Akther", "Munni Begum", "Riya Begum", "Shahara Begum", "Rahima Akther", "Nasima Akter",
         "Farhana Begum", "Taslima Akther", "Mahfuza Begum", "Shirin Sultana"]
BOYS = ["Rahim Ahmed", "Karim Hossain", "Imran Hasan", "Tanvir Ahmed", "Sabbir Hossain", "Arif Billah", "Fahim Ahmed",
        "Jubayer Ahmed", "Mahfuj Ahmed", "Nasir Uddin", "Abdullah Al Mamun", "Hasan Mahmud", "Sakib Ahmed",
        "Mohi Uddin", "Rabbi Ahmed", "Shuhan Ahmed", "Aiyan Muzahid", "Samiul Hasan", "Nazmul Islam", "Munsur Ali",
        "Ujjol Ahmed", "Emon Miah", "Rifad Ahmed", "Labib Ahmed", "Yasin Ahmed", "Numan Ahmed", "Amad Ahmed",
        "Jakaria Ahmed", "Rahid Miah", "Saifullah Miah"]
HINDU_GIRLS = ["Chaiti Rani Das", "Suma Rani Malakar", "Rittika Sutradhar", "Shantona Rani Das", "Anonnya Sutradhar"]
HINDU_BOYS = ["Nirob Malakar", "Arnob Sutradhar", "Joy Barua", "Shuvo Dey"]
FATHERS = ["Abdul Hannan", "Shamsul Alom", "Md Kayes Ahmed", "Sadek Ali", "Abdul Gafoor", "Firuj Ali", "Jalal Miah",
           "Mohammed Ali", "Abdul Karim", "Md Abdul Latif", "Ashik Miah", "Md Fozlu Miah", "Mozammil Ali",
           "Moyna Miah", "Shahin Miah", "Kutub Ali", "Md Dudu Miah", "Layek Ahmed", "Safique Miah", "Anhar Ali"]
MOTHERS = ["Sumi Begum", "Zahira Begum", "Salma Begum", "Nazma Begum", "Rahela Begum", "Husna Begum", "Sayera Begum",
           "Rina Begum", "Nasima Begum", "Dilara Begum", "Sabana Begum", "Hasna Begum", "Shilpi Begum", "Asma Begum",
           "Ruksana Begum", "Minara Begum", "Lucky Begum", "Fatema Begum", "Jesmin Begum", "Sultana Begum"]
VILLAGES = ["Thanagaon", "Sultanpur", "Niyamothpur", "Poriarkhai", "Bethkhai", "Esamothi", "Brahman Shason", "Gupalpur",
            "Kajirgaon", "Sunathita", "Tahirpur", "Atgaon", "Raysrodda", "Husenpur", "Thanagaon Majpara"]
SCHOOLS = ["Sultanpur Government Primary School", "Thanagaon Model Primary School", "Esamothi Ideal School",
           "Niyamothpur Primary School", "Poriarkhai Kindergarten", "Brahman Shason High School", "Bethkhai Primary School"]
SPONSORS = ["Upobritti (Govt. stipend)", "Local Zakat Fund", "Mr. Alam (village donor)", "RRS Scholarship Fund", ""]
OCCUPATIONS = ["Farmer", "Businessman", "Teacher", "Day labourer", "Expatriate worker", "Shopkeeper", "Driver", "Service holder"]


# ------------------------------------------------------------------ users / staff
def seed_users():
    for uname, role, first, sup in (("admin", "super_admin", "System Admin", True),
                                    ("headmaster", "headmaster", "Md. Shahjahan Khan", False)):
        u, _ = User.objects.get_or_create(username=uname, defaults={
            "role": role, "first_name": first, "is_staff": True, "is_superuser": sup})
        u.set_password(PASSWORD)
        u.save()


def seed_staff():
    sections = {}
    for i, (name, desig, kind, subj, gender, uname) in enumerate(STAFF):
        role = {"head": "headmaster", "office": "staff"}.get(kind, "teacher")
        u, _ = User.objects.get_or_create(username=uname, defaults={"role": role, "first_name": name})
        u.set_password(PASSWORD)
        u.save()
        s, _ = Staff.objects.get_or_create(name=name, defaults={
            "user": u, "designation": desig, "kind": kind, "subject_area": subj, "gender": gender,
            "mobile": f"017{10000000 + i * 1111111:08d}"[:11], "employee_id": f"EMP-{100 + i}", "joining_date": date(2022, 1, 10),
            "address": "Thanagaon, Cox's Bazar"})
        if not s.user_id:
            s.user = u
            s.save(update_fields=["user"])
    teachers = list(Staff.objects.filter(kind="teacher"))
    for i, sec in enumerate(Section.objects.all()):
        if teachers and not sec.class_teacher_id:
            sec.class_teacher = teachers[i % len(teachers)]
            sec.save(update_fields=["class_teacher"])


# ------------------------------------------------------------------ students
def _person(rng, level, gender, religion):
    if religion == "Hindu":
        return rng.choice(HINDU_GIRLS if gender == "F" else HINDU_BOYS)
    return rng.choice(GIRLS if gender == "F" else BOYS)


def _make_student(rng, level, session_year, gender=None):
    gender = gender or rng.choice("FFFM")        # girl-majority school
    religion = rng.choices(["Islam", "Hindu", "Buddhist", "Christian"], [90, 7, 2, 1])[0]
    birth_year = session_year - (level + 6) + rng.choice([0, 0, 1, -1])
    dob = date(birth_year, rng.randint(1, 12), rng.randint(1, 28))
    village = rng.choice(VILLAGES)
    father, mother = rng.choice(FATHERS), rng.choice(MOTHERS)
    phone = f"01{rng.choice('3456789')}{rng.randint(10000000, 99999999)}"
    return Student.objects.create(
        name=_person(rng, level, gender, religion).upper(), gender=gender, dob=dob, religion=religion,
        blood_group=rng.choice(["A+", "B+", "O+", "AB+", "O+", "B+", "A-", "O-"]),
        birth_certificate_no=f"{birth_year}{rng.randint(10 ** 12, 10 ** 13 - 1)}",
        phone=phone, present_address=f"{village}, Cox's Bazar Sadar", permanent_address=f"{village}, Cox's Bazar Sadar",
        father_name=father.upper(), father_phone=phone, father_occupation=rng.choice(OCCUPATIONS),
        mother_name=mother.upper(), mother_occupation=rng.choice(["Housewife", "Housewife", "Teacher", "Tailor"]),
        guardian_name=father.upper(), guardian_relation="Father", guardian_phone=phone,
        admission_date=date(max(session_year - level + 5, 2022), 1, rng.randint(2, 20)),
        previous_school=rng.choice(SCHOOLS), previous_class="Five" if level == 6 else "",
        sponsor=rng.choice(SPONSORS))


def seed_students(rng, per_section=(12, 9), year=2026):
    session = AcademicSession.objects.get(name=str(year))
    prev = AcademicSession.objects.filter(name=str(year - 1)).first()
    groups = {g.name: g for g in Group.objects.all()}
    opt = {c: Subject.objects.filter(code=c).first() for c in ("126", "134", "151")}
    created = 0
    for cls in SchoolClass.objects.all():
        for sec_i, sec_name in enumerate(("A", "B")):
            sec, _ = Section.objects.get_or_create(school_class=cls, name=sec_name)
            for roll in range(1, per_section[sec_i] + 1):
                if cls.has_groups:
                    # Science and Arts have students; Commerce is enabled but empty (as in the real school)
                    gname = "Science" if (roll % 2 == 1) == (sec_name == "A") else "Arts"
                    group = groups[gname]
                    fourth = opt["126"] if (gname == "Science" and roll % 3) else (opt["134"] if roll % 2 else opt["151"]) \
                        if gname == "Arts" else None
                else:
                    group, fourth = None, (opt["134"] if roll % 3 == 0 else (opt["151"] if roll % 3 == 1 else None))
                s = _make_student(rng, cls.level, year)
                Enrollment.objects.create(student=s, session=session, school_class=cls, section=sec, group=group,
                                          roll=roll, fourth_subject=fourth)
                if prev and cls.level > 6:         # last year's placement one class down
                    lower = SchoolClass.objects.get(level=cls.level - 1)
                    psec, _ = Section.objects.get_or_create(school_class=lower, name=sec_name)
                    Enrollment.objects.create(student=s, session=prev, school_class=lower, section=psec,
                                              group=group if lower.has_groups else None, roll=roll,
                                              fourth_subject=fourth if lower.has_groups else None)
                created += 1
    return created


# ------------------------------------------------------------------ marks
def fill_random_marks(exam, rng, only_empty=False, absent_rate=0.004):
    """Realistic random marks: each student has an ability; a few students are weak, a few absent."""
    enrollments = exam_enrollments(exam)
    cs = class_subjects_for(exam.school_class)
    existing = {(m.enrollment_id, m.subject_id) for m in Mark.objects.filter(exam=exam)}
    to_create = []
    for e in enrollments:
        ability = rng.choice([rng.uniform(0.30, 0.45)] * 1 + [rng.uniform(0.5, 0.8)] * 5 + [rng.uniform(0.8, 0.97)] * 4)
        for c in subjects_for_enrollment(e, cs):
            if only_empty and (e.id, c.subject_id) in existing:
                continue
            if (e.id, c.subject_id) in existing:
                Mark.objects.filter(enrollment=e, exam=exam, subject=c.subject).delete()
            subj = c.subject
            m = Mark(enrollment=e, exam=exam, subject=subj)
            if rng.random() < absent_rate:
                m.absent = True
            else:
                for comp in subj.components:
                    ratio = min(1.0, max(0.0, rng.gauss(ability, 0.09)))
                    setattr(m, comp["key"], round(comp["max"] * ratio))
            to_create.append(m)
    Mark.objects.bulk_create(to_create)
    return len(to_create)


@transaction.atomic
def seed_demo(seed=2026, fill_all=False):
    rng = random.Random(seed)
    bootstrap.ensure_default_structure()
    bootstrap.create_session("2025")
    cur = bootstrap.create_session("2026", make_current=True)
    seed_users()
    seed_staff()
    if not Student.objects.exists():
        seed_students(rng)
    for s in AcademicSession.objects.all():
        bootstrap.ensure_standard_exams(s)
    filled = 0
    for exam in Exam.objects.all():
        if exam.marks.exists():
            continue
        past = exam.session.name == "2025"
        if past and exam.school_class.level == 10:
            continue                                   # last year's class 10 left the school
        current_done = exam.exam_type in ("half_yearly", "pre_test")
        if past or current_done or fill_all:
            filled += fill_random_marks(exam, rng)
        if past:
            exam.is_published = True
            exam.save(update_fields=["is_published"])
        elif current_done:
            exam.is_published = exam.exam_type == "half_yearly"
            exam.save(update_fields=["is_published"])
    return {"students": Student.objects.count(), "enrollments": Enrollment.objects.count(),
            "exams": Exam.objects.count(), "marks": Mark.objects.count(), "session": cur.name}


def flush_demo():
    Mark.objects.all().delete()
    Exam.objects.all().delete()
    Enrollment.objects.all().delete()
    Student.objects.all().delete()
    Staff.objects.all().delete()
    User.objects.exclude(is_superuser=True).delete()
