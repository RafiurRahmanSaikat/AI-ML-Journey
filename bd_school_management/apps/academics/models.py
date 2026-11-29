from django.db import models


class AcademicClass(models.Model):
    name = models.CharField(
        max_length=50, unique=True, help_text="e.g., Class 6, Class 10"
    )
    numeric_value = models.IntegerField(unique=True, help_text="6, 7, 8, 9, 10")

    def __str__(self):
        return self.name


class Section(models.Model):
    name = models.CharField(max_length=50, help_text="e.g., Section A, Science Group")
    academic_class = models.ForeignKey(
        AcademicClass, on_delete=models.CASCADE, related_name="sections"
    )

    def __str__(self):
        return f"{self.academic_class.name} - {self.name}"


class Subject(models.Model):
    name = models.CharField(max_length=150)
    code = models.CharField(
        max_length=10, unique=True, help_text="e.g., 101 for Bangla 1st"
    )
    academic_classes = models.ManyToManyField(AcademicClass, related_name="subjects")

    total_marks = models.PositiveIntegerField(default=100)
    has_practical = models.BooleanField(default=False)

    # Component breakdown marks
    cq_marks = models.PositiveIntegerField(default=0)
    mcq_marks = models.PositiveIntegerField(default=0)
    written_marks = models.PositiveIntegerField(default=0)
    practical_marks = models.PositiveIntegerField(default=0)
    short_answer_marks = models.PositiveIntegerField(default=0)

    is_optional = models.BooleanField(
        default=False, help_text="4th subject / optional subject"
    )

    def __str__(self):
        return f"{self.name} ({self.code})"
