"""Application configuration for the news app."""

from django.apps import AppConfig


class NewsConfig(AppConfig):
    """Configuration for the ``news`` app."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'news'

    def ready(self):
        """Register the signal handlers when Django starts."""
        # Importing the module registers the signal handlers.
        from . import signals  # noqa: F401
