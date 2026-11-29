from django.db import models
from apps.accounts.models import StudentProfile
from apps.academics.models import Subject


class Exam(models.Model):
    EXAM_TYPES = [
        ("Half-Yearly", "Half-Yearly"),
        ("Annual", "Annual"),
        ("Pre-Test", "Pre-Test (Class 10)"),
        ("Test", "Test (Class 10)"),
    ]
    name = models.CharField(max_length=100, choices=EXAM_TYPES)
    academic_year = models.PositiveIntegerField(default=2026)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.academic_year})"


class StudentMark(models.Model):
    student = models.ForeignKey(
        StudentProfile, on_delete=models.CASCADE, related_name="marks"
    )
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)

    # Obtained component marks
    cq_obtained = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    mcq_obtained = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    written_obtained = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    practical_obtained = models.DecimalField(
        max_digits=5, decimal_places=2, default=0.0
    )
    short_answer_obtained = models.DecimalField(
        max_digits=5, decimal_places=2, default=0.0
    )

    total_obtained = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    letter_grade = models.CharField(max_length=2, default="F")
    grade_point = models.DecimalField(max_digits=3, decimal_places=2, default=0.00)
    is_passed = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        # Calculate total marks obtained
        self.total_obtained = (
            self.cq_obtained
            + self.mcq_obtained
            + self.written_obtained
            + self.practical_obtained
            + self.short_answer_obtained
        )

        # NCTB Component-wise pass verification logic (33% per component rule)
        passed = True
        if (
            self.subject.cq_marks > 0
            and (float(self.cq_obtained) / self.subject.cq_marks) < 0.33
        ):
            passed = False
        if (
            self.subject.mcq_marks > 0
            and (float(self.mcq_obtained) / self.subject.mcq_marks) < 0.33
        ):
            passed = False
        if (
            self.subject.written_marks > 0
            and (float(self.written_obtained) / self.subject.written_marks) < 0.33
        ):
            passed = False
        if (
            self.subject.practical_marks > 0
            and (float(self.practical_obtained) / self.subject.practical_marks) < 0.33
        ):
            passed = False

        self.is_passed = passed

        # Grading Logic (NCTB Scale)
        percentage = (float(self.total_obtained) / self.subject.total_marks) * 100

        if not self.is_passed or percentage < 33:
            self.letter_grade = "F"
            self.grade_point = 0.00
        elif percentage >= 80:
            self.letter_grade = "A+"
            self.grade_point = 5.00
        elif percentage >= 70:
            self.letter_grade = "A"
            self.grade_point = 4.00
        elif percentage >= 60:
            self.letter_grade = "A-"
            self.grade_point = 3.50
        elif percentage >= 50:
            self.letter_grade = "B"
            self.grade_point = 3.00
        elif percentage >= 40:
            self.letter_grade = "C"
            self.grade_point = 2.00
        elif percentage >= 33:
            self.letter_grade = "D"
            self.grade_point = 1.00
        else:
            self.letter_grade = "F"
            self.grade_point = 0.00

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student.full_name} - {self.subject.name}: {self.total_obtained} ({self.letter_grade})"
