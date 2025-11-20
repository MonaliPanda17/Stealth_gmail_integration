"""
WebSocket consumers for real-time email updates.
"""
import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async

logger = logging.getLogger(__name__)


class EmailConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time email updates.
    
    Clients connect to receive:
    - New email notifications
    - Email count updates
    - Real-time status updates
    """
    
    async def connect(self):
        """Handle WebSocket connection."""
        # Join the "emails" group
        await self.channel_layer.group_add("emails", self.channel_name)
        await self.accept()
        
        # Send current email count on connection
        count = await self.get_email_count()
        await self.send(text_data=json.dumps({
            'type': 'connection',
            'message': 'Connected to email updates',
            'email_count': count,
        }))
        
        logger.info(f"WebSocket connected: {self.channel_name}")
    
    async def disconnect(self, close_code):
        """Handle WebSocket disconnection."""
        await self.channel_layer.group_discard("emails", self.channel_name)
        logger.info(f"WebSocket disconnected: {self.channel_name}")
    
    async def receive(self, text_data):
        """Handle messages from WebSocket client."""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'ping':
                # Respond to ping with pong
                await self.send(text_data=json.dumps({
                    'type': 'pong',
                    'timestamp': data.get('timestamp')
                }))
            elif message_type == 'get_count':
                # Send current email count
                count = await self.get_email_count()
                await self.send(text_data=json.dumps({
                    'type': 'email_count',
                    'count': count,
                }))
        except json.JSONDecodeError:
            logger.error(f"Invalid JSON received: {text_data}")
        except Exception as e:
            logger.error(f"Error handling WebSocket message: {e}")
    
    # Handler for group messages
    async def new_email(self, event):
        """Send new email notification to WebSocket."""
        await self.send(text_data=json.dumps({
            'type': 'new_email',
            'email': event['email'],
            'count': event.get('count', 0),
        }))
    
    async def email_count_update(self, event):
        """Send email count update to WebSocket."""
        await self.send(text_data=json.dumps({
            'type': 'email_count_update',
            'count': event['count'],
            'created': event.get('created', 0),
            'updated': event.get('updated', 0),
        }))
    
    @database_sync_to_async
    def get_email_count(self):
        """Get total email count from database."""
        # Import here to avoid AppRegistryNotReady error
        from .models import Email
        return Email.objects.count()

