"""
URL configuration for emails app.
"""
from django.urls import path
from . import views

urlpatterns = [
    path('connect/', views.connect_gmail, name='connect_gmail'),
    path('connection-status/<str:connection_id>/', views.connection_status, name='connection_status'),
    path('accounts/', views.list_connected_accounts, name='list_accounts'),
    path('get_firstuser/', views.get_first_user, name='get_first_user'),
    path('get_firstuser', views.get_first_user, name='get_first_user_no_slash'),
    path('fetch-emails/', views.fetch_emails, name='fetch_emails'),
    path('fetch-emails/<str:account_id>/', views.fetch_emails, name='fetch_emails_with_account'),
    path('view-emails/', views.view_emails, name='view_emails'),
    path('view-emails/<str:account_id>/', views.view_emails, name='view_emails_with_account'),
    # Stored emails API endpoints
    path('emails/', views.list_emails, name='list_emails'),
    path('emails/<int:email_id>/', views.email_detail, name='email_detail'),
    # Stored emails HTML views
    path('emails-list/', views.list_emails_html, name='list_emails_html'),
    path('emails-list/<int:email_id>/', views.email_detail_html, name='email_detail_html'),
]

