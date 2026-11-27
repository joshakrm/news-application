"""Signal handlers for the news application."""

from django.db.models.signals import post_migrate, post_save, pre_save
from django.dispatch import receiver

from .models import Article
from .permissions import create_role_groups
from .services import (
    email_article_to_subscribers,
    post_article_to_approved_api,
)


@receiver(post_migrate)
def ensure_role_groups(sender, **kwargs):
    """Create the Reader, Editor and Journalist groups after migrating."""
    if sender.name == 'news':
        create_role_groups()


@receiver(pre_save, sender=Article)
def remember_previous_approval(sender, instance, **kwargs):
    """Record whether the article was already approved before this save."""
    if instance.pk is None:
        instance._was_approved = False
        return
    instance._was_approved = sender.objects.filter(
        pk=instance.pk, approved=True
    ).exists()


@receiver(post_save, sender=Article)
def share_article_on_approval(sender, instance, **kwargs):
    """Email subscribers and log the article the moment it is approved.

    Runs only on the transition from unapproved to approved, so editing
    an already approved article does not notify subscribers again.
    """
    if kwargs.get('raw'):
        return  # Fixtures are loaded as-is, without side effects.
    if instance.approved and not getattr(instance, '_was_approved', False):
        email_article_to_subscribers(instance)
        post_article_to_approved_api(instance)
