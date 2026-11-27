"""Admin configuration for the news application."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    ApprovedArticleLog,
    Article,
    CustomUser,
    Newsletter,
    Publisher,
)


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """User admin with the role and reader subscription fields."""

    list_display = ['username', 'email', 'role', 'is_staff']
    list_filter = ['role', 'is_staff', 'is_active']
    fieldsets = UserAdmin.fieldsets + (
        ('Role', {'fields': ('role',)}),
        ('Reader subscriptions', {
            'fields': ('subscribed_publishers', 'subscribed_journalists'),
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Role', {'fields': ('email', 'role')}),
    )
    filter_horizontal = UserAdmin.filter_horizontal + (
        'subscribed_publishers', 'subscribed_journalists',
    )

    def save_related(self, request, form, formsets, change):
        """Re-apply the role's group after the admin saves the M2M fields."""
        super().save_related(request, form, formsets, change)
        form.instance.sync_role()


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    """Admin for publishers, with pickers for their staff."""

    list_display = ['name', 'owner', 'created_at']
    search_fields = ['name']
    filter_horizontal = ['editors', 'journalists']


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """Admin for articles; the approval fields are read-only."""

    list_display = ['title', 'author', 'publisher', 'approved', 'created_at']
    list_filter = ['approved', 'publisher']
    search_fields = ['title', 'content']
    # Approval happens through the editor review page so that the
    # approving editor is always recorded.
    readonly_fields = ['approved', 'approved_by', 'approved_at']


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    """Admin for newsletters, with a picker for their articles."""

    list_display = ['title', 'author', 'created_at']
    search_fields = ['title']
    filter_horizontal = ['articles']


@admin.register(ApprovedArticleLog)
class ApprovedArticleLogAdmin(admin.ModelAdmin):
    """Read-only admin view of the approved-article log."""

    list_display = ['title', 'logged_by', 'logged_at']
    readonly_fields = ['article', 'title', 'logged_by', 'logged_at']
