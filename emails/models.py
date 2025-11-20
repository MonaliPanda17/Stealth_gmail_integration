"""
Database models for the emails app.
"""
from django.db import models
from django.utils import timezone
import json


class Email(models.Model):
    """
    Model to store fetched Gmail emails.
    """
    gmail_id = models.CharField(
        max_length=255,
        unique=True,
        db_index=True,
        help_text="Gmail message ID"
    )
    thread_id = models.CharField(
        max_length=255,
        db_index=True,
        help_text="Gmail thread ID"
    )
    subject = models.TextField(
        blank=True,
        default="",
        help_text="Email subject"
    )
    from_email = models.EmailField(
        help_text="Sender email address"
    )
    to_email = models.EmailField(
        help_text="Recipient email address"
    )
    date = models.DateTimeField(
        help_text="Email date/time"
    )
    snippet = models.TextField(
        blank=True,
        default="",
        help_text="Email snippet/preview"
    )
    body = models.TextField(
        blank=True,
        default="",
        help_text="Email body content"
    )
    labels = models.JSONField(
        default=list,
        help_text="Gmail labels (e.g., INBOX, UNREAD, IMPORTANT)"
    )
    connected_account_id = models.CharField(
        max_length=255,
        db_index=True,
        help_text="Composio connected account ID"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When this email was first stored"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="When this email was last updated"
    )

    class Meta:
        ordering = ['-date', '-created_at']
        indexes = [
            models.Index(fields=['-date']),
            models.Index(fields=['connected_account_id', '-date']),
            models.Index(fields=['from_email']),
        ]

    def __str__(self):
        return f"{self.subject[:50]} - {self.from_email}"

    def has_label(self, label):
        """Check if email has a specific label."""
        return label in (self.labels or [])

    def is_unread(self):
        """Check if email is unread."""
        return self.has_label('UNREAD')

    def is_important(self):
        """Check if email is important."""
        return self.has_label('IMPORTANT')

