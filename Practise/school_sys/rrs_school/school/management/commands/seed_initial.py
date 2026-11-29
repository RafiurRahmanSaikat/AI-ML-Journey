from django.core.management.base import BaseCommand

from school.services import bootstrap, seed


class Command(BaseCommand):
    help = "Create the blank starting point: school config, session, classes 6-10, groups, 27 NCTB subjects, admin logins."

    def handle(self, *args, **opts):
        bootstrap.ensure_default_structure()
        seed.seed_users()
        self.stdout.write(self.style.SUCCESS("Ready. Logins: admin / password123 and headmaster / password123. "
                                             "Add students and staff from the website (CSV/Excel import)."))
