"""RESTful API views for third-party clients."""

from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .api_permissions import ContentPermission, IsEditor, IsReader
from .models import ApprovedArticleLog, CustomUser, Newsletter, Publisher
from .selectors import (
    approve_article,
    approved_articles,
    base_articles,
    subscribed_articles,
    visible_articles,
)
from .serializers import (
    ApprovedArticleLogSerializer,
    ArticleSerializer,
    NewsletterSerializer,
    PublisherSerializer,
    UserSerializer,
)


class ArticleListCreateView(generics.ListCreateAPIView):
    """GET: all approved articles. POST: create one (journalists only)."""

    serializer_class = ArticleSerializer
    permission_classes = [ContentPermission]
    model_name = 'article'

    def get_queryset(self):
        """Return every approved article."""
        return approved_articles()

    def perform_create(self, serializer):
        """Save the new article with the client as its author."""
        serializer.save(author=self.request.user)


class SubscribedArticleListView(generics.ListAPIView):
    """GET: approved articles from the reader's subscriptions only."""

    serializer_class = ArticleSerializer
    permission_classes = [IsReader]

    def get_queryset(self):
        """Return approved articles from the reader's subscriptions."""
        return subscribed_articles(self.request.user)


class PendingArticleListView(generics.ListAPIView):
    """GET: articles waiting for approval (editors only)."""

    serializer_class = ArticleSerializer
    permission_classes = [IsEditor]

    def get_queryset(self):
        """Return the articles that have not been approved yet."""
        return base_articles().filter(approved=False)


class ArticleDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET, PUT/PATCH or DELETE a single article."""

    serializer_class = ArticleSerializer
    permission_classes = [ContentPermission]
    model_name = 'article'

    def get_queryset(self):
        """Return the articles the client is allowed to see."""
        # Unapproved articles are hidden (404) from users who may not
        # see them, so their existence is not revealed.
        return visible_articles(self.request.user)


class ArticleApproveView(APIView):
    """POST: approve an article (editors only)."""

    permission_classes = [IsEditor]

    def post(self, request, pk):
        """Approve the article with primary key ``pk``.

        :returns: The approved article, or a 400 response if it had
            already been approved.
        :rtype: rest_framework.response.Response
        """
        article = generics.get_object_or_404(base_articles(), pk=pk)
        if not approve_article(article, request.user):
            return Response(
                {'detail': 'This article has already been approved.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(ArticleSerializer(article).data)


class NewsletterListCreateView(generics.ListCreateAPIView):
    """GET: all newsletters. POST: create one (journalists only)."""

    queryset = Newsletter.objects.select_related('author').prefetch_related(
        'articles'
    )
    serializer_class = NewsletterSerializer
    permission_classes = [ContentPermission]
    model_name = 'newsletter'

    def perform_create(self, serializer):
        """Save the new newsletter with the client as its author."""
        serializer.save(author=self.request.user)


class NewsletterDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET, PUT/PATCH or DELETE a single newsletter."""

    queryset = Newsletter.objects.select_related('author').prefetch_related(
        'articles'
    )
    serializer_class = NewsletterSerializer
    permission_classes = [ContentPermission]
    model_name = 'newsletter'


class PublisherListView(generics.ListAPIView):
    """GET: all publishers."""

    queryset = Publisher.objects.prefetch_related('editors', 'journalists')
    serializer_class = PublisherSerializer


class PublisherDetailView(generics.RetrieveAPIView):
    """GET: a single publisher."""

    queryset = Publisher.objects.prefetch_related('editors', 'journalists')
    serializer_class = PublisherSerializer


class JournalistListView(generics.ListAPIView):
    """GET: all journalists."""

    queryset = CustomUser.objects.filter(
        role=CustomUser.Role.JOURNALIST, is_active=True
    ).order_by('username')
    serializer_class = UserSerializer


class CurrentUserView(generics.RetrieveAPIView):
    """GET: the profile of the authenticated API client."""

    serializer_class = UserSerializer

    def get_object(self):
        """Return the user who made the request."""
        return self.request.user


class ApprovedArticleLogView(generics.ListCreateAPIView):
    """Log of approved articles (editors only).

    The ``post_save`` signal POSTs here whenever an article is approved,
    which simulates sharing the article with an external service.
    """

    queryset = ApprovedArticleLog.objects.select_related('article')
    serializer_class = ApprovedArticleLogSerializer
    permission_classes = [IsEditor]

    def perform_create(self, serializer):
        """Store the log entry with the article's title and the editor."""
        article = serializer.validated_data['article']
        serializer.save(title=article.title, logged_by=self.request.user)
