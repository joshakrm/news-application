"""Role groups and their model permissions.

One group exists per role. The groups are created (or repaired) after
every ``migrate`` by the ``post_migrate`` handler in ``news.signals``.
"""

from django.contrib.auth.models import Group, Permission

# Group name -> {model name: permission actions on that model}.
ROLE_PERMISSIONS = {
    'Reader': {
        'article': ['view'],
        'newsletter': ['view'],
    },
    'Editor': {
        'article': ['view', 'change', 'delete'],
        'newsletter': ['view', 'change', 'delete'],
    },
    'Journalist': {
        'article': ['add', 'view', 'change', 'delete'],
        'newsletter': ['add', 'view', 'change', 'delete'],
    },
    'Publisher': {
        'article': ['view'],
        'newsletter': ['view'],
        'publisher': ['add', 'view', 'change'],
    },
}


def create_role_groups():
    """Create the role groups and give each exactly its permissions."""
    for group_name, model_actions in ROLE_PERMISSIONS.items():
        codenames = [
            f'{action}_{model}'
            for model, actions in model_actions.items()
            for action in actions
        ]
        permissions = Permission.objects.filter(
            content_type__app_label='news',
            codename__in=codenames,
        )
        group, _ = Group.objects.get_or_create(name=group_name)
        group.permissions.set(permissions)
