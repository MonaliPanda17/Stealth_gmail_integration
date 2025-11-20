"""
URL configuration for gmail_service project.
"""
from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('emails.urls')),
    path('', RedirectView.as_view(url='/api/connect/', permanent=False), name='home'),
    path('connect/', include('emails.urls')),
]

