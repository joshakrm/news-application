"""Permission classes for the news API.

Access is decided by the model permissions of the user's role group, so
the API and the website enforce exactly the same rules.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

# HTTP method -> permission action required on the model.
METHOD_ACTIONS = {
    'POST': 'add',
    'PUT': 'change',
    'PATCH': 'change',
    'DELETE': 'delete',
}


class ContentPermission(BasePermission):
    """Role-based access to articles and newsletters.

    * Everyone who is authenticated may read (they all hold ``view``).
    * Writing needs the matching add/change/delete model permission.
    * Journalists may only change or delete their own content; editors
      may change or delete any.

    The view must define ``model_name`` (``'article'``/``'newsletter'``).
    """

    def has_permission(self, request, view):
        """Check the model permission that matches the request method.

        :returns: ``True`` if the user's role allows this kind of request
            on the view's model.
        :rtype: bool
        """
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return user.has_perm(f'news.view_{view.model_name}')
        action = METHOD_ACTIONS.get(request.method)
        return bool(action) and user.has_perm(
            f'news.{action}_{view.model_name}'
        )

    def has_object_permission(self, request, view, obj):
        """Allow reads; allow writes only to editors or the author."""
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        return user.is_editor or user.is_superuser or obj.author_id == user.pk


class IsEditor(BasePermission):
    """Allow only users with the Editor role."""

    message = 'Only editors can perform this action.'

    def has_permission(self, request, view):
        """Return ``True`` only for authenticated editors."""
        user = request.user
        return bool(user and user.is_authenticated and user.is_editor)


class IsReader(BasePermission):
    """Allow only users with the Reader role."""

    message = 'Only readers have subscriptions.'

    def has_permission(self, request, view):
        """Return ``True`` only for authenticated readers."""
        user = request.user
        return bool(user and user.is_authenticated and user.is_reader)
