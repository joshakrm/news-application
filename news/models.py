"""Database models for the news application.

The schema is normalised (3NF): every many-to-many relationship lives in
its own join table, and no attribute is stored in more than one place.
"""

from django.conf import settings
from django.contrib.auth.models import AbstractUser, Group
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse


class CustomUser(AbstractUser):
    """A user of the news site with exactly one role.

    The role decides which Django group the user belongs to, and the
    group carries the model permissions (see ``news.permissions``).

    Reader-only fields:
        ``subscribed_publishers`` and ``subscribed_journalists``.
    Journalist-only fields (reverse relations):
        ``articles`` and ``newsletters``.
    Publisher-only field (reverse relation):
        ``publisher_profile``, the publication the account owns.
    """

    class Role(models.TextChoices):
        """The four roles a user can have (stored value, label)."""

        READER = 'reader', 'Reader'
        EDITOR = 'editor', 'Editor'
        JOURNALIST = 'journalist', 'Journalist'
        PUBLISHER = 'publisher', 'Publisher'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.READER,
    )
    email = models.EmailField(unique=True)

    # Fields used only by users with the Reader role.
    subscribed_publishers = models.ManyToManyField(
        'Publisher',
        blank=True,
        related_name='subscribers',
    )
    subscribed_journalists = models.ManyToManyField(
        'self',
        symmetrical=False,
        blank=True,
        related_name='subscribers',
        limit_choices_to={'role': Role.JOURNALIST},
    )

    def __str__(self):
        """Return the user's full name, or the username if none is set."""
        return self.get_full_name() or self.username

    @property
    def is_reader(self):
        """``True`` when the user has the Reader role."""
        return self.role == self.Role.READER

    @property
    def is_editor(self):
        """``True`` when the user has the Editor role."""
        return self.role == self.Role.EDITOR

    @property
    def is_journalist(self):
        """``True`` when the user has the Journalist role."""
        return self.role == self.Role.JOURNALIST

    @property
    def is_publisher(self):
        """``True`` when the user has the Publisher role."""
        return self.role == self.Role.PUBLISHER

    @property
    def owned_publisher(self):
        """The publication this account owns, or ``None``."""
        if not self.is_publisher:
            return None
        return getattr(self, 'publisher_profile', None)

    @property
    def independent_articles(self):
        """Articles this journalist published without a publisher.

        Returns ``None`` for users who are not journalists.
        """
        if not self.is_journalist:
            return None
        return self.articles.filter(publisher__isnull=True)

    @property
    def independent_newsletters(self):
        """Newsletters authored by this journalist (``None`` otherwise)."""
        if not self.is_journalist:
            return None
        return self.newsletters.all()

    @property
    def reader_subscriptions(self):
        """Subscriptions of a reader, or ``None`` for any other role."""
        if not self.is_reader:
            return None
        return {
            'publishers': self.subscribed_publishers.all(),
            'journalists': self.subscribed_journalists.all(),
        }

    def sync_role(self):
        """Make the group membership and role-specific fields match the role.

        * The user is placed in the single group named after their role.
        * Non-readers lose any reader subscriptions, so the reader fields
          hold no value for journalists and editors.
        """
        group, _ = Group.objects.get_or_create(name=self.get_role_display())
        self.groups.set([group])
        if not self.is_reader:
            self.subscribed_publishers.clear()
            self.subscribed_journalists.clear()

    def save(self, *args, **kwargs):
        """Save the user, then bring their group in line with their role."""
        super().save(*args, **kwargs)
        self.sync_role()


class Publisher(models.Model):
    """A curated publication with its own editors and journalists.

    A publication is created when a user registers with the Publisher
    role. That ``owner`` account manages the publication's details and
    decides which editors and journalists work for it.
    """

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='publisher_profile',
        null=True,
        blank=True,
        limit_choices_to={'role': 'publisher'},
    )
    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    editors = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name='edited_publishers',
        limit_choices_to={'role': CustomUser.Role.EDITOR},
    )
    journalists = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name='publishers',
        limit_choices_to={'role': CustomUser.Role.JOURNALIST},
    )

    class Meta:
        """List publishers alphabetically by name."""

        ordering = ['name']

    def __str__(self):
        """Return the publication's name."""
        return self.name

    def get_absolute_url(self):
        """Return the URL of the publisher's detail page."""
        return reverse('news:publisher_detail', args=[self.pk])


class Article(models.Model):
    """A news article written by a journalist.

    ``publisher`` is empty for independent articles; otherwise the article
    is publisher content. Articles are only visible to readers once an
    editor has approved them.
    """

    title = models.CharField(max_length=200)
    content = models.TextField()
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='articles',
        limit_choices_to={'role': CustomUser.Role.JOURNALIST},
    )
    publisher = models.ForeignKey(
        Publisher,
        on_delete=models.CASCADE,
        related_name='articles',
        null=True,
        blank=True,
        help_text='Leave empty to publish independently.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='approved_articles',
        null=True,
        blank=True,
        editable=False,
    )
    approved_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        """List the newest articles first."""

        ordering = ['-created_at']

    def __str__(self):
        """Return the article's title."""
        return self.title

    @property
    def is_independent(self):
        """``True`` when the article has no publisher."""
        return self.publisher_id is None

    def clean(self):
        """Validate the author's role and publisher affiliation."""
        super().clean()
        if self.author_id is None:
            return
        if not self.author.is_journalist:
            raise ValidationError(
                {'author': 'Only journalists can author articles.'}
            )
        if self.publisher_id and not self.publisher.journalists.filter(
            pk=self.author_id
        ).exists():
            raise ValidationError(
                {'publisher': 'The author does not write for this publisher.'}
            )

    def get_absolute_url(self):
        """Return the URL of the article's detail page."""
        return reverse('news:article_detail', args=[self.pk])


class Newsletter(models.Model):
    """A curated collection of articles."""

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='newsletters',
    )
    articles = models.ManyToManyField(
        Article,
        blank=True,
        related_name='newsletters',
    )

    class Meta:
        """List the newest newsletters first."""

        ordering = ['-created_at']

    def __str__(self):
        """Return the newsletter's title."""
        return self.title

    def get_absolute_url(self):
        """Return the URL of the newsletter's detail page."""
        return reverse('news:newsletter_detail', args=[self.pk])


class ApprovedArticleLog(models.Model):
    """Record written by ``POST /api/approved/`` for every approval.

    This stands in for sharing the approved article with an external
    service, while keeping the integration inside this project.
    """

    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='approval_logs',
    )
    title = models.CharField(max_length=200)
    logged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='approval_logs',
    )
    logged_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """List the most recent log entries first."""

        ordering = ['-logged_at']

    def __str__(self):
        """Return the logged title with the time it was logged."""
        return f'{self.title} (logged {self.logged_at:%Y-%m-%d %H:%M})'
