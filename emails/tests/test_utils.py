"""
Test utilities and helpers.
"""
from django.utils import timezone
from emails.models import Email


def create_test_email(**kwargs):
    """Helper function to create a test email."""
    defaults = {
        'gmail_id': f"test_{timezone.now().timestamp()}",
        'thread_id': 'thread_test',
        'subject': 'Test Email',
        'from_email': 'sender@example.com',
        'to_email': 'recipient@example.com',
        'date': timezone.now(),
        'snippet': 'Test snippet',
        'body': 'Test body',
        'labels': ['INBOX'],
        'connected_account_id': 'acc_test'
    }
    defaults.update(kwargs)
    return Email.objects.create(**defaults)


def create_multiple_test_emails(count=5, **kwargs):
    """Helper function to create multiple test emails."""
    emails = []
    for i in range(count):
        email = create_test_email(
            gmail_id=f"test_{i}",
            subject=f"Test Email {i}",
            **kwargs
        )
        emails.append(email)
    return emails

