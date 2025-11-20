"""
Tests for Celery tasks.
"""
from django.test import TestCase
from unittest.mock import MagicMock, patch
from emails.tasks import fetch_all_accounts_emails


class CeleryTaskTest(TestCase):
    """Test cases for Celery tasks."""
    
    @patch('emails.tasks.ComposioGmailService')
    @patch('emails.tasks.get_channel_layer')
    def test_fetch_all_accounts_emails(self, mock_channel_layer, mock_service_class):
        """Test fetch_all_accounts_emails task."""
        # Mock service
        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        
        # Mock accounts
        mock_service.get_connected_accounts.return_value = [
            {'id': 'acc_1', 'name': 'test@gmail.com', 'status': 'ACTIVE'}
        ]
        
        # Mock email fetching
        mock_service.fetch_emails.return_value = [
            {
                'gmail_id': 'msg1',
                'thread_id': 'thread1',
                'subject': 'Test',
                'from_email': 'sender@example.com',
                'to_email': 'recipient@example.com',
                'date': 'Mon, 1 Jan 2024 12:00:00 +0000',
                'snippet': 'Snippet',
                'body': 'Body',
                'labels': ['INBOX']
            }
        ]
        
        # Mock save result
        mock_service.save_emails_to_database.return_value = {
            'created': 1,
            'updated': 0,
            'total': 1
        }
        
        # Mock channel layer - return None to skip WebSocket broadcasting in tests
        mock_channel_layer.return_value = None
        
        # Run task (synchronously for testing)
        result = fetch_all_accounts_emails()
        
        self.assertTrue(result['success'])
        self.assertEqual(result['accounts_processed'], 1)
        self.assertEqual(result['total_created'], 1)
        self.assertEqual(result['total_fetched'], 1)
    
    @patch('emails.tasks.ComposioGmailService')
    def test_fetch_all_accounts_emails_no_accounts(self, mock_service_class):
        """Test task when no accounts connected."""
        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.get_connected_accounts.return_value = []
        
        result = fetch_all_accounts_emails()
        
        self.assertFalse(result['success'])
        self.assertEqual(result['accounts_processed'], 0)
        self.assertIn('No connected Gmail accounts', result['message'])

