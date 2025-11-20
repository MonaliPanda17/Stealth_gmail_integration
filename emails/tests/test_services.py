"""
Tests for ComposioGmailService.
"""
from django.test import TestCase
from unittest.mock import MagicMock, patch
from emails.services import ComposioGmailService
from emails.models import Email


class ComposioGmailServiceTest(TestCase):
    """Test cases for ComposioGmailService."""
    
    def setUp(self):
        """Set up test data."""
        self.service = ComposioGmailService()
    
    @patch('emails.services.Composio')
    def test_init(self, mock_composio):
        """Test service initialization."""
        service = ComposioGmailService()
        self.assertIsNotNone(service)
    
    @patch('emails.services.Composio')
    def test_get_connected_accounts(self, mock_composio):
        """Test getting connected accounts."""
        # Mock Composio response - create proper mock objects
        from unittest.mock import Mock
        mock_account1 = Mock()
        mock_account1.id = 'acc_1'
        mock_account1.name = 'test@gmail.com'
        mock_account1.status = 'ACTIVE'
        
        mock_account2 = Mock()
        mock_account2.id = 'acc_2'
        mock_account2.name = 'test2@gmail.com'
        mock_account2.status = 'ACTIVE'
        
        mock_accounts = MagicMock()
        mock_accounts.items = [mock_account1, mock_account2]
        
        mock_composio_instance = MagicMock()
        mock_composio_instance.connected_accounts.list.return_value = mock_accounts
        mock_composio.return_value = mock_composio_instance
        
        service = ComposioGmailService()
        accounts = service.get_connected_accounts()
        
        self.assertEqual(len(accounts), 2)
        self.assertEqual(accounts[0]['id'], 'acc_1')
        self.assertEqual(accounts[0]['name'], 'test@gmail.com')
    
    def test_save_emails_to_database(self):
        """Test saving emails to database."""
        emails_data = [
            {
                'gmail_id': 'msg1',
                'thread_id': 'thread1',
                'subject': 'Test Email 1',
                'from_email': 'sender1@example.com',
                'to_email': 'recipient@example.com',
                'date': 'Mon, 1 Jan 2024 12:00:00 +0000',
                'snippet': 'Snippet 1',
                'body': 'Body 1',
                'labels': ['INBOX', 'UNREAD']
            },
            {
                'gmail_id': 'msg2',
                'thread_id': 'thread2',
                'subject': 'Test Email 2',
                'from_email': 'sender2@example.com',
                'to_email': 'recipient@example.com',
                'date': 'Mon, 1 Jan 2024 13:00:00 +0000',
                'snippet': 'Snippet 2',
                'body': 'Body 2',
                'labels': ['INBOX']
            }
        ]
        
        result = self.service.save_emails_to_database(
            emails=emails_data,
            connected_account_id='acc_123'
        )
        
        self.assertEqual(result['created'], 2)
        self.assertEqual(result['updated'], 0)
        self.assertEqual(result['total'], 2)
        
        # Verify emails were saved
        self.assertEqual(Email.objects.count(), 2)
        self.assertTrue(Email.objects.filter(gmail_id='msg1').exists())
        self.assertTrue(Email.objects.filter(gmail_id='msg2').exists())
        
        # Test duplicate handling (update instead of create)
        result2 = self.service.save_emails_to_database(
            emails=emails_data,
            connected_account_id='acc_123'
        )
        
        self.assertEqual(result2['created'], 0)
        self.assertEqual(result2['updated'], 2)

