from django.apps import AppConfig


class CorestructuresConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "CoreStructures"
    verbose_name = "CoreStructures"

    def ready(self):
        import CoreStructures.signals  # noqa: F401