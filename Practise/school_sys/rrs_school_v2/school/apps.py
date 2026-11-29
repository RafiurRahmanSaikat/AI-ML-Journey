from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _bootstrap(sender, **kwargs):
    if sender.label != "school":
        return
    from .services.setup import bootstrap_defaults
    bootstrap_defaults()


class SchoolConfig(AppConfig):
    name = "school"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        post_migrate.connect(_bootstrap, sender=self)
