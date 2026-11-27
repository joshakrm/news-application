"""URL routes for the RESTful API (mounted at ``/api/``)."""

from django.urls import path
from rest_framework.authtoken.views import obtain_auth_token

from . import api_views

app_name = 'api'

urlpatterns = [
    path('token/', obtain_auth_token, name='token'),
    path('users/me/', api_views.CurrentUserView.as_view(), name='me'),
    path('journalists/', api_views.JournalistListView.as_view(),
         name='journalists'),
    path('articles/', api_views.ArticleListCreateView.as_view(),
         name='articles'),
    path('articles/subscribed/',
         api_views.SubscribedArticleListView.as_view(),
         name='articles_subscribed'),
    path('articles/pending/', api_views.PendingArticleListView.as_view(),
         name='articles_pending'),
    path('articles/<int:pk>/', api_views.ArticleDetailView.as_view(),
         name='article_detail'),
    path('articles/<int:pk>/approve/',
         api_views.ArticleApproveView.as_view(),
         name='article_approve'),
    path('newsletters/', api_views.NewsletterListCreateView.as_view(),
         name='newsletters'),
    path('newsletters/<int:pk>/', api_views.NewsletterDetailView.as_view(),
         name='newsletter_detail'),
    path('publishers/', api_views.PublisherListView.as_view(),
         name='publishers'),
    path('publishers/<int:pk>/', api_views.PublisherDetailView.as_view(),
         name='publisher_detail'),
    path('approved/', api_views.ApprovedArticleLogView.as_view(),
         name='approved'),
]
