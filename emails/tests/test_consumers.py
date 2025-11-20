"""
Tests for WebSocket consumers.
"""
from channels.testing import WebsocketCommunicator
from channels.db import database_sync_to_async
from django.test import TestCase
from django.utils import timezone

from emails.consumers import EmailConsumer
from emails.models import Email


class EmailConsumerTest(TestCase):
    """Test cases for EmailConsumer WebSocket."""
    
    async def test_websocket_connection(self):
        """Test WebSocket connection."""
        communicator = WebsocketCommunicator(EmailConsumer.as_asgi(), "/ws/emails/")
        connected, subprotocol = await communicator.connect()
        
        self.assertTrue(connected)
        
        # Should receive connection message
        response = await communicator.receive_json_from()
        self.assertEqual(response['type'], 'connection')
        self.assertIn('email_count', response)
        
        await communicator.disconnect()
    
    async def test_websocket_ping_pong(self):
        """Test ping/pong functionality."""
        communicator = WebsocketCommunicator(EmailConsumer.as_asgi(), "/ws/emails/")
        await communicator.connect()
        
        # Clear initial connection message
        await communicator.receive_json_from()
        
        # Send ping
        await communicator.send_json_to({
            'type': 'ping',
            'timestamp': 1234567890
        })
        
        # Receive pong
        response = await communicator.receive_json_from()
        self.assertEqual(response['type'], 'pong')
        self.assertEqual(response['timestamp'], 1234567890)
        
        await communicator.disconnect()
    
    async def test_websocket_get_count(self):
        """Test get_count functionality."""
        # Create test email
        now = await database_sync_to_async(timezone.now)()
        await database_sync_to_async(Email.objects.create)(
            gmail_id='test1',
            thread_id='thread1',
            subject='Test',
            from_email='test@example.com',
            to_email='recipient@example.com',
            date=now,
            connected_account_id='acc_1'
        )
        
        communicator = WebsocketCommunicator(EmailConsumer.as_asgi(), "/ws/emails/")
        await communicator.connect()
        
        # Clear initial connection message
        await communicator.receive_json_from()
        
        # Request count
        await communicator.send_json_to({'type': 'get_count'})
        
        # Receive count
        response = await communicator.receive_json_from()
        self.assertEqual(response['type'], 'email_count')
        self.assertEqual(response['count'], 1)
        
        await communicator.disconnect()
    
    async def test_websocket_new_email_message(self):
        """Test receiving new_email message."""
        communicator = WebsocketCommunicator(EmailConsumer.as_asgi(), "/ws/emails/")
        await communicator.connect()
        
        # Clear initial connection message
        await communicator.receive_json_from()
        
        # Simulate new_email event
        await communicator.send_json_to({
            'type': 'new_email',
            'email': {
                'id': 1,
                'subject': 'Test Email',
                'from_email': 'sender@example.com',
                'snippet': 'Test snippet',
                'date': None
            },
            'count': 1
        })
        
        await communicator.disconnect()
    
    async def test_websocket_email_count_update(self):
        """Test receiving email_count_update message."""
        communicator = WebsocketCommunicator(EmailConsumer.as_asgi(), "/ws/emails/")
        await communicator.connect()
        
        # Clear initial connection message
        await communicator.receive_json_from()
        
        await communicator.disconnect()

