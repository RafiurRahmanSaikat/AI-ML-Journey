import json

from django import forms

from . import models
from .models import (
    AcademicSession,
    ClassSubject,
    Enrollment,
    Exam,
    SchoolConfig,
    Section,
    Student,
    Subject,
    Teacher,
)


class StyledMixin:
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for f in self.fields.values():
            w = f.widget
            if isinstance(w, forms.CheckboxInput):
                continue
            w.attrs.setdefault("class", "inp")
            if isinstance(w, forms.Textarea):
                w.attrs.setdefault("rows", 2)


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kw):
        super().__init__(format="%Y-%m-%d", **kw)


class StudentForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Student
        exclude = ["student_id", "registration_no", "created_at"]
        widgets = {
            "dob": DateInput(),
            "admission_date": DateInput(),
            "address": forms.Textarea(attrs={"rows": 2}),
            "permanent_address": forms.Textarea(attrs={"rows": 2}),
            "remarks": forms.Textarea(attrs={"rows": 2}),
        }


class EnrollmentForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Enrollment
        fields = ["school_class", "section", "group", "roll", "fourth_subject"]

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["section"].queryset = Section.objects.filter(
            is_enabled=True
        ).select_related("school_class")
        self.fields["fourth_subject"].queryset = Subject.objects.filter(
            class_subjects__is_optional=True,
            class_subjects__is_enabled=True,
            class_subjects__school_class__level__gte=8,
            class_subjects__school_class__level__lte=10,
        ).distinct()
        self.fields["school_class"].queryset = models.SchoolClass.objects.filter(
            is_enabled=True
        )

    def clean(self):
        d = super().clean()
        cls, sec, grp = d.get("school_class"), d.get("section"), d.get("group")
        if sec and cls and sec.school_class_id != cls.id:
            self.add_error("section", "This section belongs to another class.")
        if (
            cls
            and grp
            and not cls.group_settings.filter(group=grp, is_enabled=True).exists()
        ):
            self.add_error("group", f"Group {grp} is not enabled for {cls}.")
        if cls and not grp and cls.group_settings.filter(is_enabled=True).exists():
            self.add_error(
                "group",
                f"{cls} has groups - choose one so group subjects load correctly.",
            )
        if cls and cls.level < 8 and d.get("fourth_subject"):
            self.add_error(
                "fourth_subject",
                "Optional subjects are available only for classes 8 to 10.",
            )
        if cls and cls.level > 10 and d.get("fourth_subject"):
            self.add_error(
                "fourth_subject",
                "Optional subjects are available only for classes 8 to 10.",
            )
        return d


class TeacherForm(StyledMixin, forms.ModelForm):
    create_login = forms.BooleanField(
        required=False, label="Create login (password: password123)"
    )

    class Meta:
        model = Teacher
        exclude = ["user"]
        widgets = {
            "joining_date": DateInput(),
            "address": forms.Textarea(attrs={"rows": 2}),
        }


class ConfigForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = SchoolConfig
        exclude = ["grading_scale", "combined_papers"]
        widgets = {"address": forms.Textarea(attrs={"rows": 2})}


class DocumentTemplateForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = models.DocumentTemplate
        fields = [
            "kind",
            "name",
            "page_size",
            "margin_mm",
            "show_header",
            "show_footer",
            "show_guardian_signature",
            "show_class_teacher_signature",
            "show_headmaster_signature",
            "custom_text",
            "is_default",
        ]
        widgets = {"custom_text": forms.Textarea(attrs={"rows": 4})}


class SessionForm(StyledMixin, forms.ModelForm):
    create_exams = forms.BooleanField(
        required=False,
        initial=True,
        label="Create standard exams (Half Yearly / Annual; Class 10: Half Yearly / Pre-Test / Test)",
    )

    class Meta:
        model = AcademicSession
        fields = ["name", "start_date", "end_date", "is_current"]
        widgets = {"start_date": DateInput(), "end_date": DateInput()}


class ExamForm(StyledMixin, forms.ModelForm):
    grading_json = forms.CharField(
        required=False,
        label="Custom grading scale (JSON, optional)",
        widget=forms.Textarea(attrs={"rows": 4, "class": "inp mono"}),
        help_text='Blank = school grading scale. Rows: {"min":80,"max":100,"grade":"A+","gp":5}',
    )

    class Meta:
        model = Exam
        fields = [
            "session",
            "school_class",
            "name",
            "exam_type",
            "start_date",
            "end_date",
            "pass_mark",
            "require_component_pass",
            "combine_papers",
            "is_published",
        ]
        widgets = {"start_date": DateInput(), "end_date": DateInput()}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        if self.instance.pk and self.instance.grading_scale:
            self.fields["grading_json"].initial = json.dumps(
                self.instance.grading_scale, indent=1
            )

    def clean_grading_json(self):
        raw = self.cleaned_data.get("grading_json", "").strip()
        if not raw:
            return None
        try:
            rows = json.loads(raw)
            assert isinstance(rows, list) and all(
                {"min", "max", "grade", "gp"} <= set(r) for r in rows
            )
        except Exception:
            raise forms.ValidationError(
                "Provide a JSON list of {min, max, grade, gp} rows."
            )
        return rows

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.grading_scale = self.cleaned_data.get("grading_json")
        if commit:
            obj.save()
        return obj


class SubjectForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Subject
        fields = [
            "code",
            "name",
            "name_bn",
            "category",
            "religion",
            "counts_in_result",
            "is_enabled",
        ]


class SectionForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Section
        fields = ["school_class", "name", "class_teacher", "is_enabled"]
