from django.apps import AppConfig


class PoliciesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "policies"

    def ready(self) -> None:
        import policies.signals  # noqa: F401
        import policies.risk.signals  # noqa: F401

        # NOTE: the APScheduler is intentionally NOT started here. ready() runs for
        # every management command (migrate, test, shell, ...), and the scheduler's
        # DjangoJobStore queries tables that may not exist yet. See
        # open_insure/scheduler.py for where it is started.
