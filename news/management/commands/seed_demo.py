"""Management command that loads a small set of demo data."""

from django.core.management.base import BaseCommand
from django.db import transaction

from news.models import Article, CustomUser, Newsletter, Publisher

DEMO_PASSWORD = 'DemoPass123!'

DEMO_USERS = [
    # (username, first name, last name, role)
    ('reader', 'Riya', 'Naidoo', CustomUser.Role.READER),
    ('editor', 'Elena', 'Marsh', CustomUser.Role.EDITOR),
    ('journalist', 'Jamal', 'Okafor', CustomUser.Role.JOURNALIST),
    ('freelancer', 'Freya', 'Lindqvist', CustomUser.Role.JOURNALIST),
    ('publisher', 'Paolo', 'Ferreira', CustomUser.Role.PUBLISHER),
]


class Command(BaseCommand):
    """Create demo accounts and content for trying out the site.

    Run it with ``python manage.py seed_demo``. Running it again does
    nothing if the demo data already exists.
    """

    help = 'Create demo users, a publisher, articles and a newsletter.'

    @transaction.atomic
    def handle(self, *args, **options):
        """Create the demo users, publisher, articles and newsletter."""
        if CustomUser.objects.filter(username='editor').exists():
            self.stdout.write('Demo data already exists; nothing to do.')
            return

        users = {}
        for username, first_name, last_name, role in DEMO_USERS:
            users[username] = CustomUser.objects.create_user(
                username=username,
                email=f'{username}@example.com',
                password=DEMO_PASSWORD,
                first_name=first_name,
                last_name=last_name,
                role=role,
            )

        publisher = Publisher.objects.create(
            owner=users['publisher'],
            name='The Harbour Herald',
            description='Local reporting from the waterfront and beyond.',
        )
        publisher.editors.add(users['editor'])
        publisher.journalists.add(users['journalist'])

        users['reader'].subscribed_publishers.add(publisher)
        users['reader'].subscribed_journalists.add(users['freelancer'])

        # Approved articles are created directly as approved history, so
        # ``bulk_create`` is used to skip the approval notifications.
        Article.objects.bulk_create([
            Article(
                title='Ferry service to resume after harbour repairs',
                content='The morning ferry returns to its full timetable '
                        'on Monday after six weeks of repairs to the '
                        'eastern pier.\n\nCommuters can expect the first '
                        'sailing at 06:15.',
                author=users['journalist'], publisher=publisher,
                approved=True, approved_by=users['editor'],
            ),
            Article(
                title='Inside the community garden feeding a suburb',
                content='What began as three raised beds behind a library '
                        'now supplies fresh vegetables to forty '
                        'households every week.',
                author=users['freelancer'],
                approved=True, approved_by=users['editor'],
            ),
        ])
        Article.objects.create(
            title='Council to vote on new cycle lanes',
            content='Councillors will decide on Thursday whether to fund '
                    'twelve kilometres of protected cycle lanes.',
            author=users['journalist'], publisher=publisher,
        )

        newsletter = Newsletter.objects.create(
            title='The Weekend Read',
            description='A hand-picked selection of the week\'s stories.',
            author=users['freelancer'],
        )
        newsletter.articles.set(Article.objects.filter(approved=True))

        self.stdout.write(self.style.SUCCESS(
            'Demo data created. Log in as reader, editor, journalist, '
            f'freelancer or publisher with the password {DEMO_PASSWORD}'
        ))
