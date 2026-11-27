"""URL routes for the news website."""

from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = 'news'

urlpatterns = [
    # Accounts
    path('accounts/register/', views.register, name='register'),
    path('accounts/login/', auth_views.LoginView.as_view(), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(), name='logout'),

    # Articles
    path('', views.article_list, name='article_list'),
    path('feed/', views.subscribed_feed, name='subscribed_feed'),
    path('articles/mine/', views.my_articles, name='my_articles'),
    path('articles/new/', views.article_create, name='article_create'),
    path('articles/<int:pk>/', views.article_detail, name='article_detail'),
    path('articles/<int:pk>/edit/', views.article_update,
         name='article_update'),
    path('articles/<int:pk>/delete/', views.article_delete,
         name='article_delete'),

    # Editor review
    path('review/', views.review_queue, name='review_queue'),
    path('articles/<int:pk>/approve/', views.article_approve,
         name='article_approve'),

    # Newsletters
    path('newsletters/', views.newsletter_list, name='newsletter_list'),
    path('newsletters/new/', views.newsletter_create,
         name='newsletter_create'),
    path('newsletters/<int:pk>/', views.newsletter_detail,
         name='newsletter_detail'),
    path('newsletters/<int:pk>/edit/', views.newsletter_update,
         name='newsletter_update'),
    path('newsletters/<int:pk>/delete/', views.newsletter_delete,
         name='newsletter_delete'),

    # Publishers and journalists
    path('publishers/', views.publisher_list, name='publisher_list'),
    path('publishers/manage/', views.publisher_manage,
         name='publisher_manage'),
    path('publishers/<int:pk>/', views.publisher_detail,
         name='publisher_detail'),
    path('publishers/<int:pk>/subscribe/', views.publisher_subscribe,
         name='publisher_subscribe'),
    path('journalists/', views.journalist_list, name='journalist_list'),
    path('journalists/<int:pk>/', views.journalist_detail,
         name='journalist_detail'),
    path('journalists/<int:pk>/subscribe/', views.journalist_subscribe,
         name='journalist_subscribe'),
]
