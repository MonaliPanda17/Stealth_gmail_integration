"""
Tests for Email model.
"""
from django.test import TestCase
from django.utils import timezone
from emails.models import Email


class EmailModelTest(TestCase):
    """Test cases for Email model."""
    
    def setUp(self):
        """Set up test data."""
        self.email = Email.objects.create(
            gmail_id='test123',
            thread_id='thread123',
            subject='Test Email',
            from_email='sender@example.com',
            to_email='recipient@example.com',
            date=timezone.now(),
            snippet='Test snippet',
            body='Test body content',
            labels=['INBOX', 'UNREAD'],
            connected_account_id='acc_123'
        )
    
    def test_email_creation(self):
        """Test email creation."""
        self.assertEqual(self.email.gmail_id, 'test123')
        self.assertEqual(self.email.subject, 'Test Email')
        self.assertEqual(self.email.from_email, 'sender@example.com')
        self.assertTrue(self.email.is_unread())
        self.assertFalse(self.email.is_important())
    
    def test_email_str(self):
        """Test email string representation."""
        self.assertIn('Test Email', str(self.email))
        self.assertIn('sender@example.com', str(self.email))
    
    def test_has_label(self):
        """Test has_label method."""
        self.assertTrue(self.email.has_label('INBOX'))
        self.assertTrue(self.email.has_label('UNREAD'))
        self.assertFalse(self.email.has_label('IMPORTANT'))
    
    def test_is_unread(self):
        """Test is_unread method."""
        self.assertTrue(self.email.is_unread())
        
        # Remove UNREAD label
        self.email.labels = ['INBOX']
        self.email.save()
        self.assertFalse(self.email.is_unread())
    
    def test_is_important(self):
        """Test is_important method."""
        self.assertFalse(self.email.is_important())
        
        # Add IMPORTANT label
        self.email.labels = ['INBOX', 'IMPORTANT']
        self.email.save()
        self.assertTrue(self.email.is_important())
    
    def test_unique_gmail_id(self):
        """Test that gmail_id must be unique."""
        with self.assertRaises(Exception):
            Email.objects.create(
                gmail_id='test123',  # Duplicate
                thread_id='thread456',
                subject='Another Email',
                from_email='other@example.com',
                to_email='recipient@example.com',
                date=timezone.now(),
                connected_account_id='acc_456'
            )


class EmailModelQueryTest(TestCase):
    """Test cases for Email model queries."""
    
    def setUp(self):
        """Set up test data."""
        from datetime import timedelta
        now = timezone.now()
        
        self.email1 = Email.objects.create(
            gmail_id='msg1',
            thread_id='thread1',
            subject='Important Email',
            from_email='boss@company.com',
            to_email='employee@company.com',
            date=now,
            snippet='Urgent',
            body='This is important',
            labels=['INBOX', 'UNREAD', 'IMPORTANT'],
            connected_account_id='acc_1'
        )
        
        self.email2 = Email.objects.create(
            gmail_id='msg2',
            thread_id='thread2',
            subject='Newsletter',
            from_email='news@example.com',
            to_email='user@example.com',
            date=now - timedelta(days=1),
            snippet='Weekly news',
            body='News content',
            labels=['INBOX'],
            connected_account_id='acc_1'
        )
        
        self.email3 = Email.objects.create(
            gmail_id='msg3',
            thread_id='thread3',
            subject='Spam',
            from_email='spam@spam.com',
            to_email='user@example.com',
            date=now - timedelta(days=2),
            snippet='Buy now',
            body='Spam content',
            labels=['SPAM'],
            connected_account_id='acc_2'
        )
    
    def test_filter_by_account(self):
        """Test filtering emails by account."""
        emails = Email.objects.filter(connected_account_id='acc_1')
        self.assertEqual(emails.count(), 2)
    
    def test_filter_by_label(self):
        """Test filtering emails by label."""
        # SQLite doesn't support contains lookup on JSONField
        # Use Python-level filtering for compatibility
        all_emails = Email.objects.all()
        emails = [e for e in all_emails if 'UNREAD' in (e.labels or [])]
        self.assertEqual(len(emails), 1)
        self.assertEqual(emails[0].gmail_id, 'msg1')
    
    def test_search_by_subject(self):
        """Test searching emails by subject."""
        from django.db.models import Q
        emails = Email.objects.filter(Q(subject__icontains='Important'))
        self.assertEqual(emails.count(), 1)
    
    def test_search_by_from_email(self):
        """Test searching emails by sender."""
        from django.db.models import Q
        emails = Email.objects.filter(Q(from_email__icontains='boss'))
        self.assertEqual(emails.count(), 1)
    
    def test_ordering(self):
        """Test email ordering (newest first)."""
        emails = Email.objects.all()
        self.assertEqual(emails[0].gmail_id, 'msg1')  # Most recent
        self.assertEqual(emails[2].gmail_id, 'msg3')  # Oldest

