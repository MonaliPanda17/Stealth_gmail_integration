"""
Celery configuration for gmail_service project.
"""
import os
import sys
from celery import Celery
from django.conf import settings

# Set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gmail_service.settings')

app = Celery('gmail_service')

# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
# - namespace='CELERY' means all celery-related configuration keys
#   should have a `CELERY_` prefix.
app.config_from_object('django.conf:settings', namespace='CELERY')

# Windows-specific: Use solo pool to avoid multiprocessing issues
if sys.platform == 'win32':
    app.conf.worker_pool = 'solo'
    app.conf.worker_max_tasks_per_child = 1

# Load task modules from all registered Django apps.
app.autodiscover_tasks()

