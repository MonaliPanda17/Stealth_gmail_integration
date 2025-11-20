"""
Tests for views and API endpoints.
"""
from django.test import TestCase, Client
from django.utils import timezone
from django.urls import reverse
from unittest.mock import patch
import json
from datetime import timedelta

from emails.models import Email


class EmailAPITest(TestCase):
    """Test cases for Email API endpoints."""
    
    def setUp(self):
        """Set up test data."""
        self.client = Client()
        
        # Create test emails
        self.email1 = Email.objects.create(
            gmail_id='msg1',
            thread_id='thread1',
            subject='Test Email 1',
            from_email='sender1@example.com',
            to_email='recipient@example.com',
            date=timezone.now(),
            snippet='Snippet 1',
            body='Body 1',
            labels=['INBOX', 'UNREAD'],
            connected_account_id='acc_123'
        )
        
        self.email2 = Email.objects.create(
            gmail_id='msg2',
            thread_id='thread2',
            subject='Test Email 2',
            from_email='sender2@example.com',
            to_email='recipient@example.com',
            date=timezone.now() - timedelta(days=1),
            snippet='Snippet 2',
            body='Body 2',
            labels=['INBOX'],
            connected_account_id='acc_123'
        )
    
    def test_list_emails(self):
        """Test listing emails API."""
        url = reverse('list_emails')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        
        self.assertTrue(data['success'])
        self.assertEqual(data['count'], 2)
        self.assertEqual(len(data['emails']), 2)
    
    def test_list_emails_pagination(self):
        """Test email list pagination."""
        url = reverse('list_emails')
        response = self.client.get(url, {'page': 1, 'per_page': 1})
        
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        
        self.assertEqual(len(data['emails']), 1)
        self.assertEqual(data['page'], 1)
        self.assertEqual(data['total_pages'], 2)
    
    def test_list_emails_search(self):
        """Test email list search."""
        url = reverse('list_emails')
        response = self.client.get(url, {'search': 'Test Email 1'})
        
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['emails'][0]['subject'], 'Test Email 1')
    
    def test_list_emails_filter_by_label(self):
        """Test filtering emails by label."""
        url = reverse('list_emails')
        response = self.client.get(url, {'label': 'UNREAD'})
        
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['emails'][0]['gmail_id'], 'msg1')
    
    def test_email_detail(self):
        """Test email detail API."""
        url = reverse('email_detail', args=[self.email1.id])
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        
        self.assertTrue(data['success'])
        self.assertEqual(data['email']['gmail_id'], 'msg1')
        self.assertEqual(data['email']['subject'], 'Test Email 1')
    
    def test_email_detail_not_found(self):
        """Test email detail for non-existent email."""
        url = reverse('email_detail', args=[99999])
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 404)
        data = json.loads(response.content)
        self.assertFalse(data['success'])


class EmailConnectionTest(TestCase):
    """Test cases for Gmail connection endpoints."""
    
    def setUp(self):
        """Set up test data."""
        self.client = Client()
    
    @patch('emails.services.ComposioGmailService.connect_gmail_account')
    def test_connect_gmail_post(self, mock_connect):
        """Test POST to connect Gmail."""
        mock_connect.return_value = {
            'id': 'conn_123',
            'status': 'PENDING',
            'redirect_url': 'https://oauth.example.com/auth'
        }
        
        url = reverse('connect_gmail')
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertTrue(data['success'])
        self.assertEqual(data['connection_id'], 'conn_123')
    
    def test_connect_gmail_get(self):
        """Test GET to connect Gmail (shows UI)."""
        url = reverse('connect_gmail')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Connect Gmail')
    
    @patch('emails.services.ComposioGmailService.get_connected_accounts')
    def test_list_connected_accounts(self, mock_get_accounts):
        """Test listing connected accounts."""
        mock_get_accounts.return_value = [
            {'id': 'acc_1', 'name': 'test@gmail.com', 'status': 'ACTIVE'},
            {'id': 'acc_2', 'name': 'test2@gmail.com', 'status': 'ACTIVE'},
        ]
        
        url = reverse('list_accounts')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertTrue(data['success'])
        self.assertEqual(len(data['accounts']), 2)


class EmailFetchTest(TestCase):
    """Test cases for email fetching."""
    
    def setUp(self):
        """Set up test data."""
        self.client = Client()
    
    @patch('emails.services.ComposioGmailService.get_connected_accounts')
    @patch('emails.services.ComposioGmailService.fetch_emails')
    def test_fetch_emails(self, mock_fetch, mock_get_accounts):
        """Test fetching emails."""
        mock_get_accounts.return_value = [
            {'id': 'acc_1', 'name': 'test@gmail.com', 'status': 'ACTIVE'}
        ]
        
        mock_fetch.return_value = [
            {
                'gmail_id': 'msg1',
                'subject': 'Test Email',
                'from_email': 'sender@example.com',
                'to_email': 'recipient@example.com',
                'date': 'Mon, 1 Jan 2024 12:00:00 +0000',
                'snippet': 'Snippet',
                'body': 'Body',
                'labels': ['INBOX']
            }
        ]
        
        url = reverse('fetch_emails')
        response = self.client.get(url, {'max_results': 10})
        
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertTrue(data['success'])
        self.assertEqual(data['count'], 1)
        self.assertEqual(len(data['emails']), 1)
    
    @patch('emails.services.ComposioGmailService.get_connected_accounts')
    def test_fetch_emails_no_accounts(self, mock_get_accounts):
        """Test fetching emails when no accounts connected."""
        mock_get_accounts.return_value = []
        
        url = reverse('fetch_emails')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 404)
        data = json.loads(response.content)
        self.assertFalse(data['success'])
        self.assertIn('No connected Gmail accounts', data['error'])


class EmailViewTest(TestCase):
    """Test cases for HTML views."""
    
    def setUp(self):
        """Set up test data."""
        self.client = Client()
        
        self.email = Email.objects.create(
            gmail_id='msg1',
            thread_id='thread1',
            subject='Test Email',
            from_email='sender@example.com',
            to_email='recipient@example.com',
            date=timezone.now(),
            snippet='Snippet',
            body='Body',
            labels=['INBOX'],
            connected_account_id='acc_123'
        )
    
    def test_view_emails_html(self):
        """Test view_emails HTML page."""
        url = reverse('view_emails')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Gmail Emails')
        self.assertContains(response, 'Test Email')
    
    def test_list_emails_html(self):
        """Test list_emails HTML page."""
        url = reverse('list_emails_html')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Email')
    
    def test_email_detail_html(self):
        """Test email detail HTML page."""
        url = reverse('email_detail_html', args=[self.email.id])
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Email')
        self.assertContains(response, 'sender@example.com')
    
    def test_email_detail_html_not_found(self):
        """Test email detail HTML for non-existent email."""
        url = reverse('email_detail_html', args=[99999])
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 404)

