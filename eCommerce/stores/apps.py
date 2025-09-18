"""
Application configuration for the ``stores`` app.

Keeping a dedicated ``AppConfig`` lets us centralize startup hooks
without polluting other modules. The ``ready`` method ensures signal
handlers are registered exactly once when Django loads the app.
"""

from django.apps import AppConfig


class StoresConfig(AppConfig):
    """Configure default auto field and register signal handlers."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "stores"

    def ready(self):
        """Import signal handlers so receivers get connected.

        Delayed import avoids issues with model import ordering.
        """
        from . import signals  # noqa: F401 (import for side effects)
