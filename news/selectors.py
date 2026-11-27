"""Reusable queries shared by the website views and the API."""

from django.db.models import Q
from django.utils import timezone

from .models import Article


def base_articles():
    """All articles with their related author and publisher preloaded."""
    return Article.objects.select_related('author', 'publisher')


def approved_articles():
    """Articles that have been approved and are visible to everyone."""
    return base_articles().filter(approved=True)


def visible_articles(user):
    """Articles the given user is allowed to open.

    Editors see everything, journalists see approved articles plus their
    own drafts, and everybody else sees approved articles only.
    """
    if user.is_authenticated and (user.is_editor or user.is_superuser):
        return base_articles()
    if user.is_authenticated and user.is_journalist:
        return base_articles().filter(Q(approved=True) | Q(author=user))
    return approved_articles()


def subscribed_articles(reader):
    """Approved articles from the reader's publishers and journalists."""
    return approved_articles().filter(
        Q(publisher__in=reader.subscribed_publishers.all())
        | Q(author__in=reader.subscribed_journalists.all())
    ).distinct()


def approve_article(article, editor):
    """Mark the article as approved by ``editor``.

    Saving fires the ``post_save`` signal, which emails subscribers and
    logs the article to ``/api/approved/``. Returns ``False`` when the
    article was already approved and nothing was changed.
    """
    if article.approved:
        return False
    article.approved = True
    article.approved_by = editor
    article.approved_at = timezone.now()
    article.save()
    return True
