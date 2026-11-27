"""Actions performed when an article is approved.

These functions are called from the ``post_save`` signal in
``news.signals`` and are kept separate so they can be tested and mocked
independently.
"""

import logging

import requests
from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from rest_framework.authtoken.models import Token

from .models import CustomUser

logger = logging.getLogger(__name__)


def get_subscriber_emails(article):
    """Return the email addresses of readers who should get the article.

    Subscribers of the article's author always receive it; subscribers of
    the publisher receive it too when the article is publisher content.
    """
    subscribers = CustomUser.objects.filter(
        role=CustomUser.Role.READER,
        subscribed_journalists=article.author,
    )
    if article.publisher_id:
        subscribers = subscribers | CustomUser.objects.filter(
            role=CustomUser.Role.READER,
            subscribed_publishers=article.publisher,
        )
    emails = subscribers.exclude(email='').values_list('email', flat=True)
    return sorted(set(emails))


def email_article_to_subscribers(article):
    """Email the approved article to every subscriber.

    Each subscriber gets an individual message so addresses are never
    shared. Returns the number of emails sent; mail errors are logged and
    never interrupt the approval itself.
    """
    source = article.publisher.name if article.publisher_id else 'Independent'
    subject = f'New article: {article.title}'
    body = (
        f'{article.title}\n'
        f'By {article.author} ({source})\n\n'
        f'{article.content}\n\n'
        f'Read online: {settings.SITE_BASE_URL}{article.get_absolute_url()}'
    )
    sent_count = 0
    for email in get_subscriber_emails(article):
        try:
            sent_count += send_mail(
                subject, body, settings.DEFAULT_FROM_EMAIL, [email]
            )
        except Exception:  # Any mail backend failure must not block approval.
            logger.exception('Could not email article %s to %s',
                             article.pk, email)
    return sent_count


def post_article_to_approved_api(article):
    """POST the approved article to our own ``/api/approved/`` endpoint.

    The request is authenticated with the approving editor's API token.
    Returns ``True`` when the endpoint confirmed the log entry. Network
    errors are logged and reported as ``False``.
    """
    if article.approved_by is None:
        logger.warning('Article %s has no approving editor; not logged.',
                       article.pk)
        return False

    token, _ = Token.objects.get_or_create(user=article.approved_by)
    url = settings.SITE_BASE_URL.rstrip('/') + reverse('api:approved')
    try:
        response = requests.post(
            url,
            json={'article': article.pk},
            headers={'Authorization': f'Token {token.key}'},
            timeout=settings.APPROVED_API_TIMEOUT,
        )
        response.raise_for_status()
    except requests.RequestException:
        logger.exception('Could not log article %s to %s', article.pk, url)
        return False
    return True
