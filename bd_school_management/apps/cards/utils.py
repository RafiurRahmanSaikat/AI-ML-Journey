import os
from reportlab.lib.pagesizes import letter, A4
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors


def generate_admit_card_pdf(student, exam_name, output_path):
    """Generates an official Admit Card PDF for Board/School Exams."""
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30,
    )
    story = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1e3a8a"),
        alignment=1,  # Center
        spaceAfter=6,
    )

    sub_title_style = ParagraphStyle(
        "SubTitleStyle",
        parent=styles["Normal"],
        fontSize=12,
        textColor=colors.HexColor("#4b5563"),
        alignment=1,
        spaceAfter=15,
    )

    story.append(Paragraph("BANGLADESH MODEL HIGH SCHOOL", title_style))
    story.append(Paragraph(f"<b>ADMIT CARD: {exam_name.upper()}</b>", sub_title_style))
    story.append(Spacer(1, 10))

    # Student Info Table
    data = [
        [
            Paragraph("<b>Student Name:</b>", styles["Normal"]),
            Paragraph(student.full_name, styles["Normal"]),
        ],
        [
            Paragraph("<b>Birth Certificate No:</b>", styles["Normal"]),
            Paragraph(student.birth_certificate_no, styles["Normal"]),
        ],
        [
            Paragraph("<b>Father's Name:</b>", styles["Normal"]),
            Paragraph(student.father_name, styles["Normal"]),
        ],
        [
            Paragraph("<b>Mother's Name:</b>", styles["Normal"]),
            Paragraph(student.mother_name, styles["Normal"]),
        ],
        [
            Paragraph("<b>Blood Group:</b>", styles["Normal"]),
            Paragraph(student.blood_group or "N/A", styles["Normal"]),
        ],
    ]

    t = Table(data, colWidths=[150, 300])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f3f4f6")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#d1d5db")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e5e7eb")),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    story.append(t)
    story.append(Spacer(1, 40))

    # Signatures
    sig_data = [
        ["__________________________", "__________________________"],
        ["Class Teacher Signature", "Headmaster / Principal Seal & Signature"],
    ]
    sig_table = Table(sig_data, colWidths=[200, 250])
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TEXTCOLOR", (0, 1), (-1, 1), colors.HexColor("#374151")),
                ("FONTSIZE", (0, 1), (-1, 1), 10),
            ]
        )
    )
    story.append(sig_table)

    doc.build(story)
    return output_path
