from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"

    def ready(self):
        # Register the SQLite WAL pragma handler (spec §9).
        from core import db

        db.register()
