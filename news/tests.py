"""Automated tests for the news application.

Run with ``python manage.py test``. The outgoing HTTP call to
``/api/approved/`` is always mocked, so no server needs to be running.
"""

from unittest import mock

import requests
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APITestCase

from .models import (
    ApprovedArticleLog,
    Article,
    CustomUser,
    Newsletter,
    Publisher,
)
from .services import get_subscriber_emails

PASSWORD = 'S3cure-test-pass!'


def make_user(username, role):
    """Create a user with the given role and a predictable email."""
    return CustomUser.objects.create_user(
        username=username,
        email=f'{username}@example.com',
        password=PASSWORD,
        role=role,
    )


class NewsDataMixin:
    """Shared fixture data and a mocked ``requests.post`` for all tests.

    Layout:
        * ``publisher`` employs ``editor`` and ``staff_journalist``.
        * ``indie_journalist`` publishes independently.
        * ``reader`` subscribes to ``publisher`` and ``indie_journalist``.
        * ``other_reader`` has no subscriptions.
    """

    def setUp(self):
        super().setUp()
        patcher = mock.patch('news.services.requests.post')
        self.mock_post = patcher.start()
        self.addCleanup(patcher.stop)

        Role = CustomUser.Role
        self.reader = make_user('reader', Role.READER)
        self.other_reader = make_user('other_reader', Role.READER)
        self.editor = make_user('editor', Role.EDITOR)
        self.staff_journalist = make_user('staff_journalist', Role.JOURNALIST)
        self.indie_journalist = make_user('indie_journalist', Role.JOURNALIST)
        self.other_journalist = make_user('other_journalist', Role.JOURNALIST)

        self.publisher = Publisher.objects.create(name='The Herald')
        self.publisher.editors.add(self.editor)
        self.publisher.journalists.add(self.staff_journalist)
        self.other_publisher = Publisher.objects.create(name='The Gazette')
        self.other_publisher.journalists.add(self.other_journalist)

        self.reader.subscribed_publishers.add(self.publisher)
        self.reader.subscribed_journalists.add(self.indie_journalist)

        self.publisher_article = Article.objects.create(
            title='Herald story', content='Publisher content.',
            author=self.staff_journalist, publisher=self.publisher,
            approved=True, approved_by=self.editor,
        )
        self.indie_article = Article.objects.create(
            title='Indie story', content='Independent content.',
            author=self.indie_journalist, approved=True,
            approved_by=self.editor,
        )
        self.unsubscribed_article = Article.objects.create(
            title='Gazette story', content='Other publisher content.',
            author=self.other_journalist, publisher=self.other_publisher,
            approved=True, approved_by=self.editor,
        )
        self.pending_article = Article.objects.create(
            title='Pending story', content='Waiting for an editor.',
            author=self.staff_journalist, publisher=self.publisher,
        )
        # Creating the approved fixtures above triggered the signal;
        # start every test with a clean slate.
        mail.outbox.clear()
        self.mock_post.reset_mock()

    def authenticate(self, user):
        """Send the user's token with every following API request."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    @staticmethod
    def titles(response):
        """Return the set of article titles in an API list response."""
        return {article['title'] for article in response.data}


# --------------------------------------------------------------------------
# Models, roles and groups
# --------------------------------------------------------------------------

class RoleAndGroupTests(NewsDataMixin, TestCase):
    """Users are grouped by role and groups carry the right permissions."""

    def test_user_is_added_to_group_matching_role(self):
        self.assertEqual(
            list(self.reader.groups.values_list('name', flat=True)),
            ['Reader'],
        )
        self.assertEqual(
            list(self.editor.groups.values_list('name', flat=True)),
            ['Editor'],
        )
        self.assertEqual(
            list(self.indie_journalist.groups.values_list('name', flat=True)),
            ['Journalist'],
        )

    def test_changing_role_moves_user_to_new_group(self):
        self.reader.role = CustomUser.Role.JOURNALIST
        self.reader.save()
        self.assertEqual(
            list(self.reader.groups.values_list('name', flat=True)),
            ['Journalist'],
        )

    def test_reader_can_only_view(self):
        self.assertTrue(self.reader.has_perm('news.view_article'))
        self.assertTrue(self.reader.has_perm('news.view_newsletter'))
        for action in ('add', 'change', 'delete'):
            self.assertFalse(self.reader.has_perm(f'news.{action}_article'))
            self.assertFalse(
                self.reader.has_perm(f'news.{action}_newsletter')
            )

    def test_editor_can_view_change_delete_but_not_add(self):
        for action in ('view', 'change', 'delete'):
            self.assertTrue(self.editor.has_perm(f'news.{action}_article'))
            self.assertTrue(self.editor.has_perm(f'news.{action}_newsletter'))
        self.assertFalse(self.editor.has_perm('news.add_article'))
        self.assertFalse(self.editor.has_perm('news.add_newsletter'))

    def test_journalist_has_full_content_permissions(self):
        for action in ('add', 'view', 'change', 'delete'):
            self.assertTrue(
                self.indie_journalist.has_perm(f'news.{action}_article')
            )
            self.assertTrue(
                self.indie_journalist.has_perm(f'news.{action}_newsletter')
            )

    def test_reader_fields_are_none_for_journalist_and_vice_versa(self):
        self.assertIsNone(self.indie_journalist.reader_subscriptions)
        self.assertIsNone(self.reader.independent_articles)
        self.assertIsNone(self.reader.independent_newsletters)
        self.assertIsNotNone(self.reader.reader_subscriptions)
        self.assertIn(
            self.indie_article, self.indie_journalist.independent_articles
        )

    def test_subscriptions_are_cleared_when_reader_becomes_journalist(self):
        self.reader.role = CustomUser.Role.JOURNALIST
        self.reader.save()
        self.assertEqual(self.reader.subscribed_publishers.count(), 0)
        self.assertEqual(self.reader.subscribed_journalists.count(), 0)


# --------------------------------------------------------------------------
# API: authentication
# --------------------------------------------------------------------------

class ApiAuthenticationTests(NewsDataMixin, APITestCase):
    """Token login and rejection of anonymous clients."""

    def test_token_endpoint_returns_token_for_valid_credentials(self):
        response = self.client.post(reverse('api:token'), {
            'username': 'reader', 'password': PASSWORD,
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data['token'], Token.objects.get(user=self.reader).key
        )

    def test_token_endpoint_rejects_wrong_password(self):
        response = self.client.post(reverse('api:token'), {
            'username': 'reader', 'password': 'wrong-password',
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_anonymous_client_cannot_list_articles(self):
        response = self.client.get(reverse('api:articles'))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_token_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION='Token not-a-real-token')
        response = self.client.get(reverse('api:articles'))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_every_role_can_list_approved_articles(self):
        for user in (self.reader, self.editor, self.indie_journalist):
            self.authenticate(user)
            response = self.client.get(reverse('api:articles'))
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(self.titles(response), {
                'Herald story', 'Indie story', 'Gazette story',
            })

    def test_current_user_endpoint_reports_role_specific_fields(self):
        self.authenticate(self.reader)
        response = self.client.get(reverse('api:me'))
        self.assertEqual(response.data['role'], 'reader')
        self.assertEqual(
            response.data['subscribed_publishers'], [self.publisher.pk]
        )
        self.assertIsNone(response.data['independent_articles'])

        self.authenticate(self.indie_journalist)
        response = self.client.get(reverse('api:me'))
        self.assertIsNone(response.data['subscribed_publishers'])
        self.assertEqual(
            response.data['independent_articles'], [self.indie_article.pk]
        )


# --------------------------------------------------------------------------
# API: reader access and subscriptions
# --------------------------------------------------------------------------

class ReaderApiTests(NewsDataMixin, APITestCase):
    """Readers get their subscribed content and can only view."""

    def setUp(self):
        super().setUp()
        self.authenticate(self.reader)

    def test_subscribed_returns_only_subscribed_content(self):
        response = self.client.get(reverse('api:articles_subscribed'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.titles(response), {'Herald story', 'Indie story'}
        )

    def test_subscribed_excludes_unapproved_articles(self):
        response = self.client.get(reverse('api:articles_subscribed'))
        self.assertNotIn('Pending story', self.titles(response))

    def test_subscribed_is_empty_without_subscriptions(self):
        self.authenticate(self.other_reader)
        response = self.client.get(reverse('api:articles_subscribed'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_subscribed_updates_when_subscriptions_change(self):
        self.reader.subscribed_publishers.remove(self.publisher)
        self.reader.subscribed_journalists.add(self.other_journalist)
        response = self.client.get(reverse('api:articles_subscribed'))
        self.assertEqual(
            self.titles(response), {'Indie story', 'Gazette story'}
        )

    def test_subscribed_is_forbidden_for_non_readers(self):
        for user in (self.editor, self.indie_journalist):
            self.authenticate(user)
            response = self.client.get(reverse('api:articles_subscribed'))
            self.assertEqual(
                response.status_code, status.HTTP_403_FORBIDDEN
            )

    def test_reader_can_retrieve_approved_article(self):
        response = self.client.get(
            reverse('api:article_detail', args=[self.indie_article.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], 'Indie story')

    def test_reader_cannot_retrieve_unapproved_article(self):
        response = self.client.get(
            reverse('api:article_detail', args=[self.pending_article.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_reader_cannot_create_article(self):
        response = self.client.post(reverse('api:articles'), {
            'title': 'Reader story', 'content': 'Not allowed.',
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Article.objects.filter(title='Reader story').exists())

    def test_reader_cannot_update_or_delete_article(self):
        url = reverse('api:article_detail', args=[self.indie_article.pk])
        response = self.client.put(url, {'title': 'x', 'content': 'y'})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(
            Article.objects.filter(pk=self.indie_article.pk).exists()
        )

    def test_reader_cannot_approve_article(self):
        response = self.client.post(
            reverse('api:article_approve', args=[self.pending_article.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.pending_article.refresh_from_db()
        self.assertFalse(self.pending_article.approved)


# --------------------------------------------------------------------------
# API: journalist access
# --------------------------------------------------------------------------

class JournalistApiTests(NewsDataMixin, APITestCase):
    """Journalists create content and manage only their own."""

    def setUp(self):
        super().setUp()
        self.authenticate(self.staff_journalist)

    def test_journalist_can_create_independent_article(self):
        response = self.client.post(reverse('api:articles'), {
            'title': 'Fresh story', 'content': 'Brand new.',
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        article = Article.objects.get(title='Fresh story')
        self.assertEqual(article.author, self.staff_journalist)
        self.assertIsNone(article.publisher)
        self.assertFalse(article.approved)

    def test_journalist_can_create_article_for_own_publisher(self):
        response = self.client.post(reverse('api:articles'), {
            'title': 'Staff story', 'content': 'For the Herald.',
            'publisher': self.publisher.pk,
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['publisher'], self.publisher.pk)

    def test_journalist_cannot_create_for_unaffiliated_publisher(self):
        response = self.client.post(reverse('api:articles'), {
            'title': 'Sneaky story', 'content': 'Wrong publisher.',
            'publisher': self.other_publisher.pk,
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('publisher', response.data)

    def test_journalist_cannot_self_approve_on_create(self):
        response = self.client.post(reverse('api:articles'), {
            'title': 'Self approved', 'content': 'Nice try.',
            'approved': True,
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertFalse(Article.objects.get(title='Self approved').approved)
        self.mock_post.assert_not_called()

    def test_create_with_missing_fields_fails(self):
        response = self.client.post(reverse('api:articles'), {'title': ''})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('title', response.data)
        self.assertIn('content', response.data)

    def test_journalist_can_see_own_unapproved_article(self):
        response = self.client.get(
            reverse('api:article_detail', args=[self.pending_article.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_journalist_can_update_own_article(self):
        response = self.client.put(
            reverse('api:article_detail', args=[self.pending_article.pk]),
            {'title': 'Pending story v2', 'content': 'Revised.',
             'publisher': self.publisher.pk},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.pending_article.refresh_from_db()
        self.assertEqual(self.pending_article.title, 'Pending story v2')

    def test_journalist_cannot_update_someone_elses_article(self):
        response = self.client.put(
            reverse('api:article_detail', args=[self.indie_article.pk]),
            {'title': 'Hijacked', 'content': 'Not mine.'},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_journalist_can_delete_own_article(self):
        response = self.client.delete(
            reverse('api:article_detail', args=[self.pending_article.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            Article.objects.filter(pk=self.pending_article.pk).exists()
        )

    def test_journalist_cannot_delete_someone_elses_article(self):
        response = self.client.delete(
            reverse('api:article_detail', args=[self.indie_article.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_journalist_cannot_approve_article(self):
        response = self.client.post(
            reverse('api:article_approve', args=[self.pending_article.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


# --------------------------------------------------------------------------
# API: editor access
# --------------------------------------------------------------------------

class EditorApiTests(NewsDataMixin, APITestCase):
    """Editors review, approve, update and delete, but do not create."""

    def setUp(self):
        super().setUp()
        self.authenticate(self.editor)

    def test_editor_can_list_pending_articles(self):
        response = self.client.get(reverse('api:articles_pending'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.titles(response), {'Pending story'})

    def test_pending_list_is_forbidden_for_other_roles(self):
        self.authenticate(self.reader)
        response = self.client.get(reverse('api:articles_pending'))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_can_approve_article(self):
        response = self.client.post(
            reverse('api:article_approve', args=[self.pending_article.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['approved'])
        self.pending_article.refresh_from_db()
        self.assertTrue(self.pending_article.approved)
        self.assertEqual(self.pending_article.approved_by, self.editor)
        self.assertIsNotNone(self.pending_article.approved_at)

    def test_approved_article_appears_in_public_list(self):
        self.client.post(
            reverse('api:article_approve', args=[self.pending_article.pk])
        )
        response = self.client.get(reverse('api:articles'))
        self.assertIn('Pending story', self.titles(response))

    def test_approving_twice_fails(self):
        url = reverse('api:article_approve', args=[self.pending_article.pk])
        self.client.post(url)
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_approving_missing_article_returns_404(self):
        response = self.client.post(
            reverse('api:article_approve', args=[999999])
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_editor_cannot_approve_through_update(self):
        response = self.client.patch(
            reverse('api:article_detail', args=[self.pending_article.pk]),
            {'approved': True},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.pending_article.refresh_from_db()
        self.assertFalse(self.pending_article.approved)

    def test_editor_can_update_any_article(self):
        response = self.client.patch(
            reverse('api:article_detail', args=[self.indie_article.pk]),
            {'title': 'Indie story (edited)'},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.indie_article.refresh_from_db()
        self.assertEqual(self.indie_article.title, 'Indie story (edited)')

    def test_editor_can_delete_article(self):
        response = self.client.delete(
            reverse('api:article_detail', args=[self.indie_article.pk])
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            Article.objects.filter(pk=self.indie_article.pk).exists()
        )

    def test_editor_cannot_create_article(self):
        response = self.client.post(reverse('api:articles'), {
            'title': 'Editor story', 'content': 'Editors do not write.',
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


# --------------------------------------------------------------------------
# API: newsletters
# --------------------------------------------------------------------------

class NewsletterApiTests(NewsDataMixin, APITestCase):
    """Newsletter visibility and role-based management."""

    def setUp(self):
        super().setUp()
        self.newsletter = Newsletter.objects.create(
            title='Weekly digest', description='The best of the week.',
            author=self.indie_journalist,
        )
        self.newsletter.articles.add(self.indie_article)
        self.list_url = reverse('api:newsletters')
        self.detail_url = reverse(
            'api:newsletter_detail', args=[self.newsletter.pk]
        )

    def test_anonymous_client_cannot_view_newsletters(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_reader_can_view_newsletters(self):
        self.authenticate(self.reader)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.data['title'], 'Weekly digest')
        self.assertEqual(response.data['articles'], [self.indie_article.pk])

    def test_reader_cannot_create_update_or_delete_newsletter(self):
        self.authenticate(self.reader)
        payload = {'title': 'Reader digest'}
        self.assertEqual(
            self.client.post(self.list_url, payload).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.put(self.detail_url, payload).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(self.detail_url).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_journalist_can_create_newsletter_with_articles(self):
        self.authenticate(self.staff_journalist)
        response = self.client.post(self.list_url, {
            'title': 'Herald highlights',
            'description': 'Top Herald stories.',
            'articles': [self.publisher_article.pk, self.indie_article.pk],
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        newsletter = Newsletter.objects.get(title='Herald highlights')
        self.assertEqual(newsletter.author, self.staff_journalist)
        self.assertEqual(newsletter.articles.count(), 2)

    def test_newsletter_rejects_unapproved_articles(self):
        self.authenticate(self.staff_journalist)
        response = self.client.post(self.list_url, {
            'title': 'Too early', 'articles': [self.pending_article.pk],
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('articles', response.data)

    def test_newsletter_requires_title(self):
        self.authenticate(self.staff_journalist)
        response = self.client.post(self.list_url, {'description': 'Untitled'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('title', response.data)

    def test_author_can_update_and_delete_own_newsletter(self):
        self.authenticate(self.indie_journalist)
        response = self.client.patch(
            self.detail_url, {'title': 'Weekly digest #2'}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_journalist_cannot_change_someone_elses_newsletter(self):
        self.authenticate(self.staff_journalist)
        response = self.client.patch(self.detail_url, {'title': 'Hijacked'})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_can_update_and_delete_but_not_create(self):
        self.authenticate(self.editor)
        response = self.client.post(self.list_url, {'title': 'Editor digest'})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.patch(
            self.detail_url, {'description': 'Edited by the desk.'}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            Newsletter.objects.filter(pk=self.newsletter.pk).exists()
        )


# --------------------------------------------------------------------------
# Approval signal: email and /api/approved/ integration
# --------------------------------------------------------------------------

class ApprovalSignalTests(NewsDataMixin, APITestCase):
    """The post_save signal emails subscribers and logs the approval."""

    def approve_pending(self):
        """Approve the pending article through the API as the editor."""
        self.authenticate(self.editor)
        return self.client.post(
            reverse('api:article_approve', args=[self.pending_article.pk])
        )

    def test_approval_emails_subscribers_only(self):
        self.approve_pending()
        recipients = [message.to for message in mail.outbox]
        # ``reader`` subscribes to the publisher; ``other_reader`` does not.
        self.assertEqual(recipients, [['reader@example.com']])
        self.assertIn('Pending story', mail.outbox[0].subject)
        self.assertIn('Waiting for an editor.', mail.outbox[0].body)

    def test_subscribers_of_journalist_and_publisher_are_not_duplicated(self):
        self.reader.subscribed_journalists.add(self.staff_journalist)
        self.other_reader.subscribed_journalists.add(self.staff_journalist)
        self.assertEqual(
            get_subscriber_emails(self.pending_article),
            ['other_reader@example.com', 'reader@example.com'],
        )

    def test_independent_article_emails_journalist_subscribers(self):
        article = Article.objects.create(
            title='Indie pending', content='Solo work.',
            author=self.indie_journalist,
        )
        self.authenticate(self.editor)
        self.client.post(reverse('api:article_approve', args=[article.pk]))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['reader@example.com'])

    def test_approval_posts_to_approved_endpoint(self):
        self.approve_pending()
        self.mock_post.assert_called_once()
        args, kwargs = self.mock_post.call_args
        self.assertTrue(args[0].endswith('/api/approved/'))
        self.assertEqual(kwargs['json'], {'article': self.pending_article.pk})
        editor_token = Token.objects.get(user=self.editor)
        self.assertEqual(
            kwargs['headers'], {'Authorization': f'Token {editor_token.key}'}
        )
        self.assertIn('timeout', kwargs)

    def test_signal_does_not_fire_for_unapproved_article(self):
        Article.objects.create(
            title='Draft', content='Not ready.', author=self.indie_journalist,
        )
        self.assertEqual(len(mail.outbox), 0)
        self.mock_post.assert_not_called()

    def test_signal_fires_once_per_article(self):
        self.approve_pending()
        self.pending_article.refresh_from_db()
        self.pending_article.title = 'Pending story (corrected)'
        self.pending_article.save()
        self.assertEqual(len(mail.outbox), 1)
        self.mock_post.assert_called_once()

    def test_approval_succeeds_when_approved_endpoint_is_down(self):
        self.mock_post.side_effect = requests.ConnectionError('server down')
        with self.assertLogs('news.services', level='ERROR'):
            response = self.approve_pending()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.pending_article.refresh_from_db()
        self.assertTrue(self.pending_article.approved)

    def test_approval_succeeds_when_email_fails(self):
        with mock.patch(
            'news.services.send_mail', side_effect=OSError('SMTP down')
        ), self.assertLogs('news.services', level='ERROR'):
            response = self.approve_pending()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.mock_post.assert_called_once()

    def test_signal_request_creates_log_entry_end_to_end(self):
        """Route the mocked ``requests.post`` into the real endpoint."""
        def forward_to_api(url, json, headers, timeout):
            client = APIClient()
            client.credentials(HTTP_AUTHORIZATION=headers['Authorization'])
            response = client.post(
                reverse('api:approved'), json, format='json'
            )
            fake_response = mock.Mock(status_code=response.status_code)
            fake_response.raise_for_status.return_value = None
            return fake_response

        self.mock_post.side_effect = forward_to_api
        self.approve_pending()
        log = ApprovedArticleLog.objects.get()
        self.assertEqual(log.article, self.pending_article)
        self.assertEqual(log.title, 'Pending story')
        self.assertEqual(log.logged_by, self.editor)


class ApprovedEndpointTests(NewsDataMixin, APITestCase):
    """Direct tests of ``/api/approved/``."""

    url = '/api/approved/'

    def test_editor_can_log_approved_article(self):
        self.authenticate(self.editor)
        response = self.client.post(
            self.url, {'article': self.indie_article.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['title'], 'Indie story')
        self.assertEqual(ApprovedArticleLog.objects.count(), 1)

    def test_unapproved_article_cannot_be_logged(self):
        self.authenticate(self.editor)
        response = self.client.post(
            self.url, {'article': self.pending_article.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(ApprovedArticleLog.objects.count(), 0)

    def test_unknown_article_cannot_be_logged(self):
        self.authenticate(self.editor)
        response = self.client.post(self.url, {'article': 999999})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_non_editors_cannot_use_endpoint(self):
        for user in (self.reader, self.indie_journalist):
            self.authenticate(user)
            response = self.client.post(
                self.url, {'article': self.indie_article.pk}
            )
            self.assertEqual(
                response.status_code, status.HTTP_403_FORBIDDEN
            )

    def test_anonymous_client_cannot_use_endpoint(self):
        response = self.client.post(
            self.url, {'article': self.indie_article.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


# --------------------------------------------------------------------------
# Website: editor review workflow and access control
# --------------------------------------------------------------------------

class WebsiteAccessTests(NewsDataMixin, TestCase):
    """Access control on the HTML views."""

    def test_home_page_shows_only_approved_articles(self):
        response = self.client.get(reverse('news:article_list'))
        self.assertContains(response, 'Herald story')
        self.assertNotContains(response, 'Pending story')

    def test_review_queue_requires_login(self):
        response = self.client.get(reverse('news:review_queue'))
        self.assertRedirects(
            response,
            f"{reverse('news:login')}?next={reverse('news:review_queue')}",
        )

    def test_review_queue_is_forbidden_for_non_editors(self):
        for user in (self.reader, self.staff_journalist):
            self.client.force_login(user)
            response = self.client.get(reverse('news:review_queue'))
            self.assertEqual(response.status_code, 403)

    def test_editor_sees_pending_articles_in_review_queue(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse('news:review_queue'))
        self.assertContains(response, 'Pending story')
        self.assertNotContains(response, 'Herald story')

    def test_editor_can_approve_from_website(self):
        self.client.force_login(self.editor)
        response = self.client.post(
            reverse('news:article_approve', args=[self.pending_article.pk])
        )
        self.assertRedirects(response, reverse('news:review_queue'))
        self.pending_article.refresh_from_db()
        self.assertTrue(self.pending_article.approved)
        self.assertEqual(self.pending_article.approved_by, self.editor)
        self.assertEqual(len(mail.outbox), 1)
        self.mock_post.assert_called_once()

    def test_approve_view_rejects_get_and_non_editors(self):
        url = reverse('news:article_approve', args=[self.pending_article.pk])
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.force_login(self.staff_journalist)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.pending_article.refresh_from_db()
        self.assertFalse(self.pending_article.approved)

    def test_unapproved_article_is_hidden_from_readers(self):
        url = reverse('news:article_detail', args=[self.pending_article.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.staff_journalist)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_journalist_can_submit_article_from_website(self):
        self.client.force_login(self.staff_journalist)
        response = self.client.post(reverse('news:article_create'), {
            'title': 'Web story', 'content': 'Written in the browser.',
            'publisher': self.publisher.pk,
        })
        article = Article.objects.get(title='Web story')
        self.assertRedirects(response, article.get_absolute_url())
        self.assertEqual(article.author, self.staff_journalist)
        self.assertFalse(article.approved)

    def test_reader_and_editor_cannot_open_article_form(self):
        for user in (self.reader, self.editor):
            self.client.force_login(user)
            response = self.client.get(reverse('news:article_create'))
            self.assertEqual(response.status_code, 403)

    def test_reader_can_subscribe_and_unsubscribe(self):
        self.client.force_login(self.other_reader)
        url = reverse('news:publisher_subscribe', args=[self.publisher.pk])
        self.client.post(url)
        self.assertIn(
            self.publisher, self.other_reader.subscribed_publishers.all()
        )
        self.client.post(url)
        self.assertNotIn(
            self.publisher, self.other_reader.subscribed_publishers.all()
        )

    def test_journalist_cannot_subscribe(self):
        self.client.force_login(self.staff_journalist)
        response = self.client.post(
            reverse('news:journalist_subscribe',
                    args=[self.indie_journalist.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_registration_assigns_role_group(self):
        response = self.client.post(reverse('news:register'), {
            'username': 'newbie', 'email': 'newbie@example.com',
            'first_name': 'New', 'last_name': 'User', 'role': 'journalist',
            'password1': PASSWORD, 'password2': PASSWORD,
        })
        self.assertRedirects(response, reverse('news:article_list'))
        user = CustomUser.objects.get(username='newbie')
        self.assertTrue(user.groups.filter(name='Journalist').exists())

    def test_registration_rejects_duplicate_email(self):
        response = self.client.post(reverse('news:register'), {
            'username': 'copycat', 'email': 'reader@example.com',
            'role': 'reader', 'password1': PASSWORD, 'password2': PASSWORD,
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            CustomUser.objects.filter(username='copycat').exists()
        )


# --------------------------------------------------------------------------
# Publisher accounts: registration and staff management
# --------------------------------------------------------------------------

class PublisherAccountTests(NewsDataMixin, TestCase):
    """Publishers register their publication and assign its staff."""

    def setUp(self):
        super().setUp()
        self.owner = make_user('owner', CustomUser.Role.PUBLISHER)
        self.publisher.owner = self.owner
        self.publisher.save()
        self.manage_url = reverse('news:publisher_manage')

    def register_publisher(self, **overrides):
        """Submit the sign-up form with the Publisher role."""
        data = {
            'username': 'newpub', 'email': 'newpub@example.com',
            'role': 'publisher', 'publisher_name': 'The Courier',
            'publisher_description': 'Regional news.',
            'password1': PASSWORD, 'password2': PASSWORD,
        }
        data.update(overrides)
        return self.client.post(reverse('news:register'), data)

    def test_registering_as_publisher_creates_publication(self):
        response = self.register_publisher()
        self.assertRedirects(response, self.manage_url)
        user = CustomUser.objects.get(username='newpub')
        self.assertTrue(user.groups.filter(name='Publisher').exists())
        publication = Publisher.objects.get(name='The Courier')
        self.assertEqual(publication.owner, user)
        self.assertEqual(user.owned_publisher, publication)

    def test_publisher_registration_requires_publication_name(self):
        response = self.register_publisher(publisher_name='  ')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CustomUser.objects.filter(username='newpub').exists())

    def test_publisher_registration_rejects_duplicate_name(self):
        response = self.register_publisher(publisher_name='the herald')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CustomUser.objects.filter(username='newpub').exists())

    def test_other_roles_do_not_create_a_publication(self):
        count = Publisher.objects.count()
        self.register_publisher(role='reader')
        self.assertEqual(Publisher.objects.count(), count)

    def test_publisher_group_permissions(self):
        for codename in ('add_publisher', 'change_publisher',
                         'view_article', 'view_newsletter'):
            self.assertTrue(self.owner.has_perm(f'news.{codename}'))
        for codename in ('add_article', 'change_article', 'delete_article',
                         'delete_publisher'):
            self.assertFalse(self.owner.has_perm(f'news.{codename}'))

    def test_publisher_can_assign_editors_and_journalists(self):
        self.client.force_login(self.owner)
        response = self.client.post(self.manage_url, {
            'name': 'The Herald', 'description': 'Updated.',
            'editors': [self.editor.pk],
            'journalists': [self.staff_journalist.pk,
                            self.indie_journalist.pk],
        })
        self.assertRedirects(response, self.manage_url)
        self.publisher.refresh_from_db()
        self.assertEqual(self.publisher.description, 'Updated.')
        self.assertEqual(
            set(self.publisher.journalists.all()),
            {self.staff_journalist, self.indie_journalist},
        )

    def test_assigned_journalist_can_then_publish_for_publisher(self):
        self.publisher.journalists.add(self.indie_journalist)
        self.client.force_login(self.indie_journalist)
        self.client.post(reverse('news:article_create'), {
            'title': 'New hire story', 'content': 'First piece.',
            'publisher': self.publisher.pk,
        })
        self.assertTrue(Article.objects.filter(
            title='New hire story', publisher=self.publisher
        ).exists())

    def test_publisher_can_remove_staff(self):
        self.client.force_login(self.owner)
        self.client.post(self.manage_url, {'name': 'The Herald'})
        self.assertEqual(self.publisher.editors.count(), 0)
        self.assertEqual(self.publisher.journalists.count(), 0)

    def test_staff_must_have_the_matching_role(self):
        self.client.force_login(self.owner)
        response = self.client.post(self.manage_url, {
            'name': 'The Herald', 'editors': [self.reader.pk],
        })
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(self.reader, self.publisher.editors.all())

    def test_publisher_only_manages_their_own_publication(self):
        self.client.force_login(self.owner)
        self.client.post(self.manage_url, {'name': 'The Herald Daily'})
        self.other_publisher.refresh_from_db()
        self.assertEqual(self.other_publisher.name, 'The Gazette')
        self.publisher.refresh_from_db()
        self.assertEqual(self.publisher.name, 'The Herald Daily')

    def test_publisher_cannot_take_an_existing_name(self):
        self.client.force_login(self.owner)
        response = self.client.post(self.manage_url, {'name': 'The Gazette'})
        self.assertEqual(response.status_code, 200)
        self.publisher.refresh_from_db()
        self.assertEqual(self.publisher.name, 'The Herald')

    def test_publisher_without_publication_can_create_one(self):
        newcomer = make_user('newcomer', CustomUser.Role.PUBLISHER)
        self.client.force_login(newcomer)
        self.client.post(self.manage_url, {'name': 'The Tribune'})
        self.assertEqual(
            Publisher.objects.get(name='The Tribune').owner, newcomer
        )

    def test_manage_page_is_forbidden_for_other_roles(self):
        for user in (self.reader, self.editor, self.staff_journalist):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.manage_url).status_code, 403)

    def test_manage_page_requires_login(self):
        response = self.client.get(self.manage_url)
        self.assertRedirects(
            response, f"{reverse('news:login')}?next={self.manage_url}"
        )

    def test_publisher_cannot_write_or_approve_articles(self):
        self.client.force_login(self.owner)
        self.assertEqual(
            self.client.get(reverse('news:article_create')).status_code, 403
        )
        response = self.client.post(
            reverse('news:article_approve', args=[self.pending_article.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_publisher_is_read_only_in_the_api(self):
        client = APIClient()
        token, _ = Token.objects.get_or_create(user=self.owner)
        client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.assertEqual(
            client.get(reverse('api:articles')).status_code,
            status.HTTP_200_OK,
        )
        response = client.post(reverse('api:articles'), {
            'title': 'Publisher story', 'content': 'Not allowed.',
        })
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
