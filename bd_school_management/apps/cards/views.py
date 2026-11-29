from django.shortcuts import get_object_or_404
from django.http import FileResponse
from apps.accounts.models import StudentProfile
from .utils import generate_admit_card_pdf


def download_admit_card(request, student_id, exam_name):
    student = get_object_or_404(StudentProfile, id=student_id)
    file_path = f"/tmp/admit_card_{student.id}.pdf"
    generate_admit_card_pdf(student, exam_name, file_path)
    return FileResponse(
        open(file_path, "rb"),
        as_attachment=True,
        filename=f"Admit_Card_{student.full_name}.pdf",
    )
