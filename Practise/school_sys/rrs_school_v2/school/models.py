from datetime import date

from django.contrib.auth.models import AbstractUser
from django.db import models

from . import defaults

BLOOD_GROUPS = [(b, b) for b in ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")]
RELIGIONS = [(r, r) for r in ("Islam", "Hindu", "Buddhist", "Christian")]


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        HEADMASTER = "headmaster", "Headmaster"
        TEACHER = "teacher", "Teacher"
        STAFF = "staff", "Staff"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.TEACHER)

    @property
    def is_manager(self):
        return self.is_superuser or self.role in (self.Role.ADMIN, self.Role.HEADMASTER)

    @property
    def can_enter_marks(self):
        return self.is_manager or self.role == self.Role.TEACHER


class AcademicSession(models.Model):
    name = models.CharField(max_length=20, unique=True, help_text="e.g. 2026")
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["-name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_current:
            AcademicSession.objects.exclude(pk=self.pk).update(is_current=False)

    @classmethod
    def current(cls):
        return cls.objects.filter(is_current=True).first() or cls.objects.first()


def default_grading_scale():
    return [dict(r) for r in defaults.GRADING_SCALE]


def default_combined():
    return dict(defaults.COMBINED_PAPERS)


class SchoolConfig(models.Model):
    """Singleton (pk=1)."""
    name = models.CharField(max_length=200, default="RRS High School H20")
    ein = models.CharField("EIIN", max_length=20, default="12187")
    estd = models.PositiveIntegerField("Established", default=2022)
    location = models.CharField(max_length=200, default="Cox's Bazar")
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    logo = models.ImageField(upload_to="logo/", blank=True, null=True)
    headmaster_name = models.CharField(max_length=120, default="Md. Shahjahan Khan")
    headmaster_signature = models.ImageField(upload_to="signatures/", blank=True, null=True)
    guardian_signature_label = models.CharField(max_length=80, default="Guardian")
    class_teacher_signature_label = models.CharField(max_length=80, default="Class teacher")
    school_motto = models.CharField(max_length=200, blank=True)
    model_test_id_prefix_boy = models.CharField(max_length=10, default="0")
    model_test_id_prefix_girl = models.CharField(max_length=10, default="1")
    model_test_id_suffix_science = models.CharField(max_length=10, default="2")
    model_test_id_suffix_commerce = models.CharField(max_length=10, default="3")
    default_pass_mark = models.PositiveSmallIntegerField(default=33, help_text="Pass percentage (NCTB = 33)")
    grading_scale = models.JSONField(default=default_grading_scale)
    combined_papers = models.JSONField(default=default_combined, blank=True,
                                       help_text='Papers graded as one unit, e.g. {"101": "102"}')
    fourth_subject_threshold = models.DecimalField(max_digits=3, decimal_places=2, default=2.00,
                                                   help_text="GP above this value from the 4th subject is added to GPA")
    student_id_pattern = models.CharField(max_length=60, default="RRS{Year}{ID:04d}",
                                          help_text="Tokens: {Year} {ID}")

    class Meta:
        verbose_name = "school configuration"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return self.name


class SchoolClass(models.Model):
    name = models.CharField(max_length=20, unique=True)
    level = models.PositiveSmallIntegerField(unique=True)
    is_enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ["level"]
        verbose_name_plural = "classes"

    def __str__(self):
        return self.name


class Group(models.Model):
    name = models.CharField(max_length=30, unique=True)
    is_enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class ClassGroup(models.Model):
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="group_settings")
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="class_settings")
    is_enabled = models.BooleanField(default=True)

    class Meta:
        unique_together = ("school_class", "group")
        ordering = ["school_class__level", "group__id"]

    def __str__(self):
        return f"{self.school_class} / {self.group}"


class Teacher(models.Model):
    class Kind(models.TextChoices):
        TEACHER = "teacher", "Teacher"
        STAFF = "staff", "Staff"
        HEAD = "head", "Head / Administration"

    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="teacher")
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.TEACHER)
    designation = models.CharField(max_length=80, default="Assistant Teacher")
    employee_id = models.CharField(max_length=30, blank=True)
    mobile = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUPS, blank=True)
    qualification = models.CharField(max_length=120, blank=True)
    joining_date = models.DateField(null=True, blank=True)
    photo = models.ImageField(upload_to="teachers/", blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["kind", "name"]

    def __str__(self):
        return self.name


class Section(models.Model):
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="sections")
    name = models.CharField(max_length=10)
    class_teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name="sections")
    is_enabled = models.BooleanField(default=True)

    class Meta:
        unique_together = ("school_class", "name")
        ordering = ["school_class__level", "name"]

    def __str__(self):
        return f"{self.school_class} - {self.name}"


class Subject(models.Model):
    CATEGORIES = [("compulsory", "Compulsory"), ("religion", "Religion"), ("science", "Science"),
                  ("humanities", "Humanities"), ("business", "Business"), ("practical", "Agriculture / Home Sc."),
                  ("school_based", "School based"), ("other", "Other")]
    name = models.CharField(max_length=150)
    name_bn = models.CharField(max_length=150, blank=True)
    code = models.CharField(max_length=10, unique=True)
    category = models.CharField(max_length=20, choices=CATEGORIES, default="other")
    religion = models.CharField(max_length=10, blank=True, help_text="Only for students of this religion")
    components = models.JSONField(default=list, help_text="[{key,label,max,pg}] - marks distribution")
    pass_overrides = models.JSONField(default=dict, blank=True,
                                      help_text='Minimum marks per pass-group, e.g. {"mcq": 9}. Blank = 33% rule')
    counts_in_result = models.BooleanField(default=True, help_text="Counts in GPA and pass/fail decision")
    is_enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    @property
    def total_marks(self):
        return sum(c["max"] for c in self.components)

    def __str__(self):
        return f"{self.code} {self.name}"


class ClassSubject(models.Model):
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="class_subjects")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="class_subjects")
    group = models.ForeignKey(Group, on_delete=models.CASCADE, null=True, blank=True,
                              help_text="Blank = every group of the class")
    is_optional = models.BooleanField(default=False, help_text="Optional / 4th subject (student chooses)")
    is_enabled = models.BooleanField(default=True)
    teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        unique_together = ("school_class", "subject", "group")
        ordering = ["school_class__level", "subject__code"]

    def __str__(self):
        return f"{self.school_class}: {self.subject}"


class Student(models.Model):
    class Gender(models.TextChoices):
        MALE = "M", "Male"
        FEMALE = "F", "Female"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        TRANSFERRED = "transferred", "Transferred out"
        PASSED_OUT = "passed_out", "Passed out"
        LEFT = "left", "Left"

    name = models.CharField(max_length=120)
    name_bn = models.CharField("Name (Bangla)", max_length=120, blank=True)
    gender = models.CharField(max_length=1, choices=Gender.choices, default=Gender.FEMALE)
    dob = models.DateField("Date of birth", null=True, blank=True)
    blood_group = models.CharField(max_length=3, choices=BLOOD_GROUPS, blank=True)
    birth_certificate_no = models.CharField(max_length=30, blank=True)
    religion = models.CharField(max_length=10, choices=RELIGIONS, default="Islam")
    nationality = models.CharField(max_length=40, default="Bangladeshi")
    father_name = models.CharField(max_length=120, blank=True)
    father_name_bn = models.CharField("Father (Bangla)", max_length=120, blank=True)
    father_phone = models.CharField(max_length=20, blank=True)
    mother_name = models.CharField(max_length=120, blank=True)
    mother_name_bn = models.CharField("Mother (Bangla)", max_length=120, blank=True)
    mother_phone = models.CharField(max_length=20, blank=True)
    guardian_name = models.CharField(max_length=120, blank=True)
    guardian_relation = models.CharField(max_length=40, blank=True)
    mobile = models.CharField("Phone", max_length=20, blank=True)
    address = models.TextField("Present address", blank=True)
    permanent_address = models.TextField(blank=True)
    previous_school = models.CharField(max_length=200, blank=True)
    sponsor = models.CharField("Sponsor / scholarship", max_length=150, blank=True)
    admission_date = models.DateField(null=True, blank=True)
    photo = models.ImageField(upload_to="students/", blank=True, null=True)
    student_id = models.CharField(max_length=30, unique=True, blank=True)
    registration_no = models.CharField("Registration no.", max_length=30, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.student_id})"

    def save(self, *args, **kwargs):
        if self.student_id:
            return super().save(*args, **kwargs)
        self.student_id = f"TMP{id(self)}"
        super().save(*args, **kwargs)
        cfg = SchoolConfig.get()
        year = (self.admission_date or date.today()).year
        try:
            sid = cfg.student_id_pattern.format_map({"Year": year, "ID": self.pk})
        except (KeyError, ValueError, IndexError):
            sid = f"RRS{year}{self.pk:04d}"
        if Student.objects.exclude(pk=self.pk).filter(student_id=sid).exists():
            sid = f"{sid}-{self.pk}"
        self.student_id = sid[:30]
        if not self.registration_no:
            self.registration_no = f"REG-{year}-{self.pk:05d}"
        super().save(update_fields=["student_id", "registration_no"])


class Enrollment(models.Model):
    """A student's placement in one academic session."""
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="enrollments")
    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE, related_name="enrollments")
    school_class = models.ForeignKey(SchoolClass, on_delete=models.PROTECT, related_name="enrollments")
    section = models.ForeignKey(Section, on_delete=models.SET_NULL, null=True, blank=True, related_name="enrollments")
    group = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, related_name="enrollments")
    roll = models.PositiveIntegerField(null=True, blank=True)
    model_test_id = models.CharField(max_length=40, blank=True, help_text="Generated seat-planning ID")
    fourth_subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                       help_text="Optional (4th) subject")
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("student", "session")
        ordering = ["school_class__level", "section__name", "roll", "student__name"]

    def __str__(self):
        return f"{self.student.name} - {self.school_class} ({self.session})"

    def save(self, *args, **kwargs):
        if self.roll is None and self.session_id and self.school_class_id:
            last_roll = Enrollment.objects.filter(
                session_id=self.session_id,
                school_class_id=self.school_class_id,
                is_active=True,
            ).exclude(pk=self.pk).order_by("-roll").values_list("roll", flat=True).first()
            self.roll = (last_roll or 0) + 1
        if not self.model_test_id and self.student_id:
            cfg = SchoolConfig.get()
            prefix = cfg.model_test_id_prefix_boy if self.student.gender == Student.Gender.MALE else cfg.model_test_id_prefix_girl
            suffix = ""
            if self.group and self.group.name.casefold() == "science":
                suffix = cfg.model_test_id_suffix_science
            elif self.group and self.group.name.casefold() == "commerce":
                suffix = cfg.model_test_id_suffix_commerce
            self.model_test_id = f"{prefix}{self.student_id}{suffix}"[:40]
        super().save(*args, **kwargs)


class Exam(models.Model):
    class Type(models.TextChoices):
        HALF_YEARLY = "half_yearly", "Half Yearly"
        ANNUAL = "annual", "Annual"
        PRE_TEST = "pre_test", "Pre-Test / Model Test"
        TEST = "test", "Test Exam"
        OTHER = "other", "Other"

    session = models.ForeignKey(AcademicSession, on_delete=models.CASCADE, related_name="exams")
    school_class = models.ForeignKey(SchoolClass, on_delete=models.CASCADE, related_name="exams")
    name = models.CharField(max_length=80)
    exam_type = models.CharField(max_length=20, choices=Type.choices, default=Type.OTHER)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    pass_mark = models.PositiveSmallIntegerField(null=True, blank=True,
                                                 help_text="Pass %. Blank = school default")
    grading_scale = models.JSONField(null=True, blank=True, help_text="Blank = school grading scale")
    component_distribution = models.JSONField(default=dict, blank=True,
                                              help_text='Per-subject max overrides {"109": {"cq": 40}}')
    require_component_pass = models.BooleanField(default=True,
                                                 help_text="Each pass-group (written / MCQ / practical) must be passed")
    combine_papers = models.BooleanField(default=True, help_text="Grade Bangla & English papers as one unit")
    is_published = models.BooleanField(default=False)

    class Meta:
        unique_together = ("session", "school_class", "name")
        ordering = ["-id", "-session__name"]

    def __str__(self):
        return f"{self.name} · {self.school_class} · {self.session}"


class Mark(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="marks")
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="marks")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="marks")
    cq = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    short = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    mcq = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    practical = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    other = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    absent = models.BooleanField(default=False)

    class Meta:
        unique_together = ("student", "exam", "subject")

    def __str__(self):
        return f"{self.student_id}/{self.exam_id}/{self.subject_id}"


class DocumentTemplate(models.Model):
    """Reusable document layout settings owned by an administrator."""
    kind = models.CharField(max_length=40)
    name = models.CharField(max_length=100)
    page_size = models.CharField(max_length=20, default="A4")
    margin_mm = models.PositiveSmallIntegerField(default=14)
    show_header = models.BooleanField(default=True)
    show_footer = models.BooleanField(default=True)
    show_guardian_signature = models.BooleanField(default=True)
    show_class_teacher_signature = models.BooleanField(default=True)
    show_headmaster_signature = models.BooleanField(default=True)
    custom_text = models.TextField(blank=True)
    is_default = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_default", "-updated_at"]
        unique_together = ("kind", "name")

    def save(self, *args, **kwargs):
        if self.is_default:
            DocumentTemplate.objects.filter(kind=self.kind).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)
