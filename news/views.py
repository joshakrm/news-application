"""Website views for the news application."""

from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import (
    ArticleForm,
    NewsletterForm,
    PublisherForm,
    RegistrationForm,
)
from .models import CustomUser, Newsletter, Publisher
from .selectors import (
    approve_article,
    approved_articles,
    base_articles,
    subscribed_articles,
    visible_articles,
)


# --------------------------------------------------------------------------
# Access-control helpers
# --------------------------------------------------------------------------

def role_required(*roles):
    """Allow a view only for logged-in users with one of ``roles``."""
    def decorator(view_func):
        """Wrap ``view_func`` with the login and role checks."""
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):
            """Run the view, or raise 403 for any other role."""
            if request.user.role not in roles:
                raise PermissionDenied
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


def content_permission_required(codename):
    """Require login and the given ``news`` model permission (else 403)."""
    def decorator(view_func):
        """Wrap ``view_func`` with the login and permission checks."""
        return login_required(
            permission_required(f'news.{codename}', raise_exception=True)(
                view_func
            )
        )
    return decorator


def check_can_modify(user, content):
    """Raise 403 unless ``user`` may change or delete ``content``.

    Editors may modify anything; journalists only their own work.
    """
    if not (user.is_editor or user.is_superuser
            or content.author_id == user.pk):
        raise PermissionDenied


# --------------------------------------------------------------------------
# Accounts
# --------------------------------------------------------------------------

def register(request):
    """Create an account and log the new user in."""
    if request.user.is_authenticated:
        return redirect('news:article_list')
    form = RegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f'Welcome, {user}! Your account is ready.')
        if user.is_publisher:
            # Send new publishers straight to their staff page.
            return redirect('news:publisher_manage')
        return redirect('news:article_list')
    return render(request, 'registration/register.html', {'form': form})


# --------------------------------------------------------------------------
# Articles
# --------------------------------------------------------------------------

def article_list(request):
    """Home page: every approved article, newest first."""
    return render(request, 'news/article_list.html', {
        'articles': approved_articles(),
        'heading': 'Latest news',
    })


@role_required(CustomUser.Role.READER)
def subscribed_feed(request):
    """Approved articles from the reader's subscriptions."""
    return render(request, 'news/article_list.html', {
        'articles': subscribed_articles(request.user),
        'heading': 'My feed',
        'empty_message': 'Subscribe to publishers or journalists to '
                         'fill your feed.',
    })


def article_detail(request, pk):
    """Show one article (drafts only to their author and to editors)."""
    article = get_object_or_404(visible_articles(request.user), pk=pk)
    user = request.user
    can_modify = user.is_authenticated and (
        user.is_editor or article.author_id == user.pk
    )
    return render(request, 'news/article_detail.html', {
        'article': article,
        'can_modify': can_modify,
    })


@role_required(CustomUser.Role.JOURNALIST)
def my_articles(request):
    """A journalist's own articles, including those awaiting approval."""
    return render(request, 'news/my_articles.html', {
        'articles': base_articles().filter(author=request.user),
    })


@content_permission_required('add_article')
def article_create(request):
    """Let a journalist submit a new article for approval."""
    form = ArticleForm(request.POST or None, author=request.user)
    if request.method == 'POST' and form.is_valid():
        article = form.save()
        messages.success(request, 'Article submitted for editor approval.')
        return redirect(article)
    return render(request, 'news/article_form.html', {
        'form': form, 'heading': 'Write an article',
    })


@content_permission_required('change_article')
def article_update(request, pk):
    """Edit an article (its author or any editor)."""
    article = get_object_or_404(base_articles(), pk=pk)
    check_can_modify(request.user, article)
    form = ArticleForm(request.POST or None, instance=article,
                       author=article.author)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Article updated.')
        return redirect(article)
    return render(request, 'news/article_form.html', {
        'form': form, 'heading': f'Edit "{article.title}"',
    })


@content_permission_required('delete_article')
def article_delete(request, pk):
    """Delete an article after confirmation (its author or any editor)."""
    article = get_object_or_404(base_articles(), pk=pk)
    check_can_modify(request.user, article)
    if request.method == 'POST':
        article.delete()
        messages.success(request, 'Article deleted.')
        return redirect('news:article_list')
    return render(request, 'news/confirm_delete.html', {
        'object': article, 'kind': 'article', 'cancel_url': article,
    })


# --------------------------------------------------------------------------
# Editor review and approval
# --------------------------------------------------------------------------

@role_required(CustomUser.Role.EDITOR)
def review_queue(request):
    """List every article that is waiting for an editor's approval."""
    return render(request, 'news/review_queue.html', {
        'articles': base_articles().filter(approved=False),
    })


@require_POST
@role_required(CustomUser.Role.EDITOR)
def article_approve(request, pk):
    """Approve an article.

    Saving the approval triggers the ``post_save`` signal, which emails
    subscribers and logs the article to ``/api/approved/``.
    """
    article = get_object_or_404(base_articles(), pk=pk)
    if approve_article(article, request.user):
        messages.success(
            request, f'"{article.title}" approved and sent to subscribers.'
        )
    else:
        messages.info(request, 'This article was already approved.')
    return redirect('news:review_queue')


# --------------------------------------------------------------------------
# Newsletters
# --------------------------------------------------------------------------

@content_permission_required('view_newsletter')
def newsletter_list(request):
    """List all newsletters."""
    return render(request, 'news/newsletter_list.html', {
        'newsletters': Newsletter.objects.select_related('author'),
    })


@content_permission_required('view_newsletter')
def newsletter_detail(request, pk):
    """Show a newsletter and its approved articles."""
    newsletter = get_object_or_404(
        Newsletter.objects.select_related('author'), pk=pk
    )
    user = request.user
    return render(request, 'news/newsletter_detail.html', {
        'newsletter': newsletter,
        'articles': newsletter.articles.filter(approved=True).select_related(
            'author', 'publisher'
        ),
        'can_modify': user.is_editor or newsletter.author_id == user.pk,
    })


@content_permission_required('add_newsletter')
def newsletter_create(request):
    """Let a journalist create a newsletter."""
    form = NewsletterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        newsletter = form.save(commit=False)
        newsletter.author = request.user
        newsletter.save()
        form.save_m2m()
        messages.success(request, 'Newsletter created.')
        return redirect(newsletter)
    return render(request, 'news/newsletter_form.html', {
        'form': form, 'heading': 'Create a newsletter',
    })


@content_permission_required('change_newsletter')
def newsletter_update(request, pk):
    """Edit a newsletter (its author or any editor)."""
    newsletter = get_object_or_404(Newsletter, pk=pk)
    check_can_modify(request.user, newsletter)
    form = NewsletterForm(request.POST or None, instance=newsletter)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Newsletter updated.')
        return redirect(newsletter)
    return render(request, 'news/newsletter_form.html', {
        'form': form, 'heading': f'Edit "{newsletter.title}"',
    })


@content_permission_required('delete_newsletter')
def newsletter_delete(request, pk):
    """Delete a newsletter after confirmation."""
    newsletter = get_object_or_404(Newsletter, pk=pk)
    check_can_modify(request.user, newsletter)
    if request.method == 'POST':
        newsletter.delete()
        messages.success(request, 'Newsletter deleted.')
        return redirect('news:newsletter_list')
    return render(request, 'news/confirm_delete.html', {
        'object': newsletter, 'kind': 'newsletter', 'cancel_url': newsletter,
    })


# --------------------------------------------------------------------------
# Publishers, journalists and subscriptions
# --------------------------------------------------------------------------

def publisher_list(request):
    """List all publishers."""
    return render(request, 'news/publisher_list.html', {
        'publishers': Publisher.objects.all(),
    })


def publisher_detail(request, pk):
    """Show a publisher, its staff and its approved articles."""
    publisher = get_object_or_404(Publisher, pk=pk)
    user = request.user
    is_subscribed = (
        user.is_authenticated and user.is_reader
        and user.subscribed_publishers.filter(pk=pk).exists()
    )
    return render(request, 'news/publisher_detail.html', {
        'publisher': publisher,
        'articles': approved_articles().filter(publisher=publisher),
        'is_subscribed': is_subscribed,
    })


@role_required(CustomUser.Role.PUBLISHER)
def publisher_manage(request):
    """Let a publisher edit their publication and assign its staff.

    The publication is normally created at registration. If the account
    has none yet (for example the role was changed later), this page
    creates it.
    """
    publisher = request.user.owned_publisher
    form = PublisherForm(request.POST or None, instance=publisher)
    if request.method == 'POST' and form.is_valid():
        publisher = form.save(commit=False)
        publisher.owner = request.user
        publisher.save()
        form.save_m2m()
        messages.success(request, 'Your publication has been saved.')
        return redirect('news:publisher_manage')
    return render(request, 'news/publisher_manage.html', {
        'form': form, 'publisher': publisher,
    })


def journalist_list(request):
    """List all journalists."""
    return render(request, 'news/journalist_list.html', {
        'journalists': CustomUser.objects.filter(
            role=CustomUser.Role.JOURNALIST, is_active=True
        ).order_by('username'),
    })


def journalist_detail(request, pk):
    """Show a journalist and their approved articles."""
    journalist = get_object_or_404(
        CustomUser, pk=pk, role=CustomUser.Role.JOURNALIST, is_active=True
    )
    user = request.user
    is_subscribed = (
        user.is_authenticated and user.is_reader
        and user.subscribed_journalists.filter(pk=pk).exists()
    )
    return render(request, 'news/journalist_detail.html', {
        'journalist': journalist,
        'articles': approved_articles().filter(author=journalist),
        'is_subscribed': is_subscribed,
    })


def toggle_subscription(subscriptions, target):
    """Add ``target`` to ``subscriptions`` or remove it if present.

    Returns ``True`` when the reader is subscribed afterwards.
    """
    if subscriptions.filter(pk=target.pk).exists():
        subscriptions.remove(target)
        return False
    subscriptions.add(target)
    return True


@require_POST
@role_required(CustomUser.Role.READER)
def publisher_subscribe(request, pk):
    """Subscribe the reader to a publisher, or unsubscribe them."""
    publisher = get_object_or_404(Publisher, pk=pk)
    subscribed = toggle_subscription(
        request.user.subscribed_publishers, publisher
    )
    verb = 'Subscribed to' if subscribed else 'Unsubscribed from'
    messages.success(request, f'{verb} {publisher}.')
    return redirect(publisher)


@require_POST
@role_required(CustomUser.Role.READER)
def journalist_subscribe(request, pk):
    """Subscribe the reader to a journalist, or unsubscribe them."""
    journalist = get_object_or_404(
        CustomUser, pk=pk, role=CustomUser.Role.JOURNALIST
    )
    subscribed = toggle_subscription(
        request.user.subscribed_journalists, journalist
    )
    verb = 'Subscribed to' if subscribed else 'Unsubscribed from'
    messages.success(request, f'{verb} {journalist}.')
    return redirect('news:journalist_detail', pk=pk)
