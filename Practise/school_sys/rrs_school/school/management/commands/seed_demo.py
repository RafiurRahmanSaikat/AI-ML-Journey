from django.core.management.base import BaseCommand

from school.services import seed


class Command(BaseCommand):
    help = "Complete demo data (staff, students, 2025+2026 sessions, exams, marks). All passwords: password123"

    def add_arguments(self, parser):
        parser.add_argument("--flush", action="store_true", help="delete students/staff/exams/marks first")
        parser.add_argument("--fill-all", action="store_true", help="also fill Annual / Test Exam marks")
        parser.add_argument("--seed", type=int, default=2026)

    def handle(self, *args, **o):
        if o["flush"]:
            seed.flush_demo()
        r = seed.seed_demo(seed=o["seed"], fill_all=o["fill_all"])
        self.stdout.write(self.style.SUCCESS(f"Demo data ready: {r}. Login admin / password123"))
