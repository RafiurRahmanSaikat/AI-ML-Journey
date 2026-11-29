from django.core.management.base import BaseCommand, CommandError

from school.models import AcademicSession, Group
from school.services import imports


class Command(BaseCommand):
    help = "Import students from a CSV/XLSX file: manage.py import_students file.csv [--session 2026] [--default-group Science]"

    def add_arguments(self, p):
        p.add_argument("path")
        p.add_argument("--session")
        p.add_argument("--default-group")

    def handle(self, *a, **o):
        session = AcademicSession.objects.filter(name=o["session"]).first() if o["session"] else AcademicSession.current()
        if not session:
            raise CommandError("Unknown session")
        group = Group.objects.filter(name__iexact=o["default_group"]).first() if o["default_group"] else None
        with open(o["path"], "rb") as f:
            f.name = o["path"]
            rep = imports.import_students(imports.read_rows(f), session=session, default_group=group)
        self.stdout.write(f"created {rep['created']}, updated {rep['updated']}, warnings {len(rep['warnings'])}, errors {len(rep['errors'])}")
        for e in rep["errors"][:20]:
            self.stderr.write(f"row {e['row']}: {e['message']}")
