"""
Service for integrating with Composio Gmail connector.
"""
import os
import logging
from typing import Optional, Dict, Any, List
from django.conf import settings
from django.utils import timezone
from composio import Composio

logger = logging.getLogger(__name__)


class ComposioGmailService:
    """Service to handle Gmail operations via Composio."""
    
    def __init__(self):
        """Initialize Composio client."""
        api_key = settings.COMPOSIO_API_KEY or os.environ.get('COMPOSIO_API_KEY')
        if not api_key:
            raise ValueError(
                "COMPOSIO_API_KEY not found. Please set it in environment variables "
                "or Django settings."
            )
        self.composio = Composio(api_key=api_key)
        # Use user_id from settings or environment, fallback to default
        self.user_id = os.environ.get('COMPOSIO_USER_ID', 'default')
        # Get auth config ID from environment first, then settings, then default
        self.gmail_auth_config_id = os.environ.get('GMAIL_AUTH_CONFIG_ID') or settings.GMAIL_AUTH_CONFIG_ID or 'ac_0BD7Q8QVMHzO'
        logger.info(f"Using Gmail auth config ID: {self.gmail_auth_config_id}, User ID: {self.user_id}")
    
    def _get_gmail_auth_config_id(self) -> str:
        """
        Get or create auth config ID for Gmail.
        
        Returns:
            Auth config ID for Gmail
        """
        try:
            # Try to get existing auth configs for Gmail
            auth_configs = self.composio.auth_configs.list(toolkit_slug="gmail")
            if auth_configs.items and len(auth_configs.items) > 0:
                # Use the most recent auth config
                auth_config = sorted(
                    auth_configs.items,
                    key=lambda x: getattr(x, 'created_at', ''),
                    reverse=True
                )[0]
                return auth_config.id
            
            # Create a new auth config if none exists
            auth_config = self.composio.auth_configs.create(
                toolkit={"slug": "gmail"},
                auth_config={
                    "type": "use_composio_managed_auth",
                    "tool_access_config": {
                        "tools_for_connected_account_creation": [],
                    },
                },
            )
            return auth_config.auth_config.id
        except Exception as e:
            logger.error(f"Error getting Gmail auth config: {e}")
            # Fallback: try to use link with a default approach
            raise
    
    def connect_gmail_account(self, callback_url: Optional[str] = None) -> Dict[str, Any]:
        """
        Connect a Gmail account via Composio using the link() method with auth_config_id.
        This is the recommended approach according to Composio documentation.
        
        Args:
            callback_url: Optional callback URL for OAuth redirect
        
        Returns:
            Dict containing connection request information with redirect_url
        """
        try:
            # Use link() method with the auth_config_id (recommended by Composio docs)
            connection_request = self.composio.connected_accounts.link(
                user_id=self.user_id,
                auth_config_id=self.gmail_auth_config_id,
                callback_url=callback_url
            )
            
            logger.info(f"Gmail connection request created: {connection_request.id}")
            return {
                'id': connection_request.id,
                'status': connection_request.status,
                'redirect_url': connection_request.redirect_url,
            }
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Error creating Gmail connection: {error_msg}")
            
            # Provide helpful error message for OAuth client issues
            if "deleted_client" in error_msg or "401" in error_msg:
                raise ValueError(
                    f"OAuth client deleted: The auth config ID '{self.gmail_auth_config_id}' has a deleted or invalid OAuth client.\n\n"
                    "This is NOT a redirect URI issue. The OAuth client credentials themselves are invalid.\n\n"
                    "Solution:\n"
                    "1. Go to https://app.composio.dev/ → Auth Configs\n"
                    "2. Find your Gmail auth config (or create a new one)\n"
                    "3. Make sure it has valid Google OAuth credentials configured\n"
                    "4. Copy the auth config ID (starts with 'ac_')\n"
                    "5. Add to .env: GMAIL_AUTH_CONFIG_ID=your-actual-auth-config-id\n"
                    f"\nCurrent auth config ID: {self.gmail_auth_config_id}\n"
                    f"Current user ID: {self.user_id}"
                )
            elif "redirect_uri" in error_msg.lower() or "redirect" in error_msg.lower():
                raise ValueError(
                    f"Redirect URI mismatch: {error_msg}\n\n"
                    "This is a redirect URI configuration issue. Check:\n"
                    "1. Your Composio auth config redirect URI settings\n"
                    "2. Google Cloud Console OAuth client redirect URIs\n"
                    "3. Make sure they match exactly"
                )
            raise
    
    def list_auth_configs(self) -> List[Dict[str, Any]]:
        """
        List all auth configs, especially useful for finding Gmail auth config ID.
        
        Returns:
            List of auth config dictionaries
        """
        try:
            # List all auth configs
            auth_configs = self.composio.auth_configs.list()
            configs = []
            for config in auth_configs.items:
                toolkit_slug = getattr(config, 'toolkit', {}).get('slug', '') if hasattr(config, 'toolkit') else ''
                configs.append({
                    'id': config.id,
                    'toolkit_slug': toolkit_slug,
                    'name': getattr(config, 'name', ''),
                })
            return configs
        except Exception as e:
            logger.error(f"Error listing auth configs: {e}")
            return []
    
    def get_connected_accounts(self) -> List[Dict[str, Any]]:
        """
        Get all connected Gmail accounts.
        
        Returns:
            List of connected account dictionaries
        """
        try:
            # Use toolkit_slugs and user_ids (plural) instead of entity and user_id
            accounts = self.composio.connected_accounts.list(
                toolkit_slugs=["gmail"],
                user_ids=[self.user_id]
            )
            return [
                {
                    'id': acc.id,
                    'name': getattr(acc, 'name', ''),
                    'status': acc.status,
                }
                for acc in accounts.items
            ]
        except Exception as e:
            logger.error(f"Error fetching connected accounts: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return []
    
    def check_connection_status(self, connection_id: str) -> Dict[str, Any]:
        """
        Check the status of a connection request.
        
        Args:
            connection_id: The ID of the connection request
            
        Returns:
            Dict with connection status information
        """
        try:
            # Use 'get' method instead of 'retrieve' (get is aliased to retrieve internally)
            connection = self.composio.connected_accounts.get(connection_id)
            return {
                'id': connection.id,
                'status': connection.status,
                'entity': getattr(connection, 'entity', ''),
            }
        except Exception as e:
            logger.error(f"Error checking connection status: {e}")
            raise
    
    def fetch_emails(
        self, 
        connected_account_id: str,
        max_results: int = 50,
        query: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Fetch emails from Gmail using Composio.
        
        Args:
            connected_account_id: The ID of the connected Gmail account
            max_results: Maximum number of emails to fetch
            query: Optional Gmail search query (e.g., "is:unread", "from:example@gmail.com")
            
        Returns:
            List of email dictionaries
        """
        try:
            # Get Gmail tools from Composio
            tools = self.composio.tools.get(
                user_id=self.user_id,
                toolkits=["GMAIL"]
            )
            
            # Find the fetch emails tool
            fetch_tool = None
            for tool in tools:
                if hasattr(tool, 'name') and 'fetch' in tool.name.lower() and 'email' in tool.name.lower():
                    fetch_tool = tool
                    break
            
            if not fetch_tool:
                # Try alternative: execute tool directly by slug
                try:
                    # Composio Gmail fetch emails tool execution
                    # Use dangerously_skip_version_check to avoid version requirement
                    response = self.composio.tools.execute(
                        user_id=self.user_id,
                        slug="GMAIL_FETCH_EMAILS",
                        arguments={
                            "connected_account_id": connected_account_id,
                            "max_results": max_results,
                            "query": query or "",
                        },
                        dangerously_skip_version_check=True
                    )
                    logger.info(f"Tool execution response type: {type(response)}, successful: {getattr(response, 'successful', 'N/A')}")
                    return self._parse_email_response(response)
                except Exception as e:
                    logger.error(f"Error executing GMAIL_FETCH_EMAILS tool: {e}")
                    # Fallback: use proxy call to Gmail API
                    return self._fetch_emails_via_proxy(connected_account_id, max_results, query)
            
            # Execute the tool
            response = fetch_tool.execute(
                connected_account_id=connected_account_id,
                max_results=max_results,
                query=query or ""
            )
            return self._parse_email_response(response)
            
        except Exception as e:
            logger.error(f"Error fetching emails: {e}")
            # Fallback to proxy method
            return self._fetch_emails_via_proxy(connected_account_id, max_results, query)
    
    def _fetch_emails_via_proxy(
        self,
        connected_account_id: str,
        max_results: int,
        query: Optional[str]
    ) -> List[Dict[str, Any]]:
        """
        Fallback method: Fetch emails using Composio proxy calls to Gmail API.
        """
        try:
            # First, list messages
            list_response = self.composio.tools.proxy(
                endpoint="/gmail/v1/users/me/messages",
                method="GET",
                connected_account_id=connected_account_id,
                parameters=[
                    {"name": "maxResults", "value": str(max_results), "type": "query"},
                    {"name": "q", "value": query or "", "type": "query"},
                ]
            )
            
            # ToolProxyResponse has .data attribute containing the actual response
            response_data = list_response.data if hasattr(list_response, 'data') else list_response
            if isinstance(response_data, dict):
                messages = response_data.get('messages', [])
            else:
                # If data is not a dict, try to access it directly
                messages = getattr(response_data, 'messages', []) if hasattr(response_data, 'messages') else []
            
            emails = []
            
            # Fetch details for each message
            for msg in messages[:max_results]:
                # Handle both dict and object access
                if isinstance(msg, dict):
                    msg_id = msg.get('id')
                else:
                    msg_id = getattr(msg, 'id', None)
                
                if not msg_id:
                    logger.warning(f"Message missing ID: {msg}")
                    continue
                
                # Get full message details
                msg_response = self.composio.tools.proxy(
                    endpoint=f"/gmail/v1/users/me/messages/{msg_id}",
                    method="GET",
                    connected_account_id=connected_account_id,
                    parameters=[
                        {"name": "format", "value": "full", "type": "query"},
                    ]
                )
                
                # Extract data from ToolProxyResponse
                msg_data = msg_response.data if hasattr(msg_response, 'data') else msg_response
                if not isinstance(msg_data, dict):
                    # Try to convert to dict if it's an object
                    msg_data = msg_data.__dict__ if hasattr(msg_data, '__dict__') else {}
                
                parsed_email = self._parse_gmail_message(msg_data)
                if parsed_email:
                    emails.append(parsed_email)
            
            return emails
            
        except Exception as e:
            logger.error(f"Error in proxy email fetch: {e}")
            return []
    
    def _parse_email_response(self, response: Any) -> List[Dict[str, Any]]:
        """
        Parse Composio tool response into email dictionaries.
        
        ToolExecutionResponse structure:
        {
            "data": {...},  # Actual tool output
            "error": None,
            "successful": True
        }
        """
        emails = []
        
        if hasattr(response, 'data'):
            response_data = response.data
        elif isinstance(response, dict):
            response_data = response.get('data', response)
        else:
            response_data = response
        
        if isinstance(response_data, dict):
            if 'messages' in response_data:
                messages = response_data['messages']
                logger.info(f"Found {len(messages)} messages in response")
            elif 'data' in response_data:
                inner_data = response_data['data']
                if isinstance(inner_data, dict) and 'messages' in inner_data:
                    messages = inner_data['messages']
                    logger.info(f"Found {len(messages)} messages in nested data")
                elif isinstance(inner_data, list):
                    messages = inner_data
                    logger.info(f"Found {len(messages)} items in data list")
                else:
                    messages = []
                    logger.warning(f"Data field exists but is not dict/list: {type(inner_data)}")
            else:
                if 'id' in response_data or 'payload' in response_data:
                    messages = [response_data]
                else:
                    messages = []
        elif isinstance(response_data, list):
            messages = response_data
            logger.info(f"Response data is a list with {len(messages)} items")
        else:
            if hasattr(response_data, 'messages'):
                messages = response_data.messages
                logger.info(f"Found messages attribute with {len(messages)} items")
            else:
                messages = []
                logger.warning(f"Could not extract messages from response_data type: {type(response_data)}")
        
        for msg in messages:
            if isinstance(msg, dict):
                parsed = self._parse_gmail_message(msg)
            elif hasattr(msg, '__dict__'):
                msg_dict = msg.__dict__ if hasattr(msg, '__dict__') else {}
                parsed = self._parse_gmail_message(msg_dict)
            else:
                logger.warning(f"Skipping message with unsupported type: {type(msg)}")
                continue
                
            if parsed:
                emails.append(parsed)
        
        logger.info(f"Parsed {len(emails)} emails from {len(messages)} messages")
        return emails
    
    def _parse_gmail_message(self, msg: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse a Gmail message into a standardized format.
        """
        try:
            # Extract message ID from various possible locations
            gmail_id = (
                msg.get('id') or 
                msg.get('messageId') or 
                (msg.get('data', {}).get('id') if isinstance(msg.get('data'), dict) else None) or
                ''
            )
            
            # Extract thread ID
            thread_id = (
                msg.get('threadId') or 
                msg.get('thread_id') or
                (msg.get('data', {}).get('threadId') if isinstance(msg.get('data'), dict) else None) or
                ''
            )
            
            # Extract payload - handle nested data structure
            payload = msg.get('payload', {})
            if not payload and isinstance(msg.get('data'), dict):
                payload = msg.get('data', {}).get('payload', {})
            
            # Extract headers
            headers = {}
            for header in payload.get('headers', []):
                name = header.get('name', '').lower()
                value = header.get('value', '')
                headers[name] = value
            
            # Extract body
            body = self._extract_body(payload)
            
            # Extract snippet
            snippet = (
                msg.get('snippet') or 
                (msg.get('data', {}).get('snippet') if isinstance(msg.get('data'), dict) else None) or
                ''
            )
            
            # Extract labels
            labels = (
                msg.get('labelIds') or 
                msg.get('labels') or
                (msg.get('data', {}).get('labelIds') if isinstance(msg.get('data'), dict) else None) or
                []
            )
            
            return {
                'gmail_id': gmail_id,
                'thread_id': thread_id,
                'subject': headers.get('subject', ''),
                'from_email': headers.get('from', ''),
                'to_email': headers.get('to', ''),
                'date': headers.get('date', ''),
                'snippet': snippet,
                'body': body,
                'labels': labels if isinstance(labels, list) else [],
            }
        except Exception as e:
            logger.error(f"Error parsing Gmail message: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {}
    
    def _extract_body(self, payload: Dict[str, Any]) -> str:
        """
        Extract email body from Gmail message payload.
        """
        body = ""
        
        # Check if it's a multipart message
        if 'parts' in payload:
            for part in payload['parts']:
                mime_type = part.get('mimeType', '')
                if mime_type == 'text/plain':
                    data = part.get('body', {}).get('data', '')
                    if data:
                        import base64
                        body = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
                        break
                elif mime_type == 'text/html' and not body:
                    data = part.get('body', {}).get('data', '')
                    if data:
                        import base64
                        body = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
        else:
            # Single part message
            mime_type = payload.get('mimeType', '')
            if mime_type in ['text/plain', 'text/html']:
                data = payload.get('body', {}).get('data', '')
                if data:
                    import base64
                    body = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
        
        # Clean the body to remove tracking URLs, unsubscribe links, and footer text
        body = self._clean_email_body(body)
        
        return body
    
    def _clean_email_body(self, body: str) -> str:
        """
        Clean email body by removing:
        - Tracking URLs with long query parameters
        - Unsubscribe links
        - Footer text (copyright, company info, etc.)
        - HTML comments and metadata
        - Excessive whitespace
        """
        if not body:
            return body
        
        import re
        
        # If HTML, extract text content first
        if '<html' in body.lower() or '<body' in body.lower():
            # Remove HTML tags but keep text content
            body = re.sub(r'<script[^>]*>.*?</script>', '', body, flags=re.DOTALL | re.IGNORECASE)
            body = re.sub(r'<style[^>]*>.*?</style>', '', body, flags=re.DOTALL | re.IGNORECASE)
            body = re.sub(r'<!--.*?-->', '', body, flags=re.DOTALL)
            body = re.sub(r'<[^>]+>', ' ', body)  # Remove HTML tags
            body = re.sub(r'&nbsp;', ' ', body)
            body = re.sub(r'&amp;', '&', body)
            body = re.sub(r'&lt;', '<', body)
            body = re.sub(r'&gt;', '>', body)
            body = re.sub(r'&quot;', '"', body)
        
        # Remove tracking URLs (long URLs with tracking parameters)
        # Pattern: URLs with long query strings containing tracking parameters
        tracking_patterns = [
            r'https?://[^\s]+(?:trk=|tracking=|utm_|ref=|source=|campaign=|email_job_alert|midToken=|midSig=)[^\s]*',
            r'https?://[^\s]{200,}',  # Very long URLs (likely tracking)
        ]
        for pattern in tracking_patterns:
            body = re.sub(pattern, '', body, flags=re.IGNORECASE)
        
        # Remove unsubscribe links and related text
        unsubscribe_patterns = [
            r'(?i)unsubscribe[:\s]*https?://[^\s]+',
            r'(?i)manage\s+alerts[:\s]*https?://[^\s]+',
            r'(?i)update\s+preferences[:\s]*https?://[^\s]+',
            r'https?://[^\s]*(?:unsubscribe|manage.*alert|update.*preference|opt.*out)[^\s]*',
        ]
        for pattern in unsubscribe_patterns:
            body = re.sub(pattern, '', body)
        
        # Remove common footer patterns
        footer_patterns = [
            r'(?i)©\s*\d{4}\s+[^\n]+(?:Corporation|Inc\.|LLC|Ltd\.)[^\n]*',
            r'(?i)linkedin[^\n]*(?:corporation|logo|registered|trademark)[^\n]*',
            r'(?i)help[:\s]*https?://[^\s]+',
            r'(?i)privacy\s+policy[:\s]*https?://[^\s]+',
            r'(?i)terms\s+of\s+service[:\s]*https?://[^\s]+',
            r'(?i)view\s+this\s+email\s+in\s+your\s+browser[^\n]*',
            r'(?i)you\s+are\s+receiving\s+this\s+email[^\n]*',
        ]
        for pattern in footer_patterns:
            body = re.sub(pattern, '', body)
        
        # Remove email signatures (common patterns)
        signature_patterns = [
            r'(?i)^--\s*$.*',  # Lines starting with --
            r'(?i)^sent\s+from\s+my\s+[^\n]+$',
            r'(?i)^best\s+regards[^\n]*$',
            r'(?i)^sincerely[^\n]*$',
        ]
        for pattern in signature_patterns:
            body = re.sub(pattern, '', body, flags=re.MULTILINE)
        
        # Remove lines that are just URLs or email addresses at the end
        lines = body.split('\n')
        cleaned_lines = []
        skip_next = False
        for i, line in enumerate(lines):
            line_stripped = line.strip()
            # Skip lines that are just URLs
            if re.match(r'^https?://', line_stripped):
                continue
            # Skip lines that are just email addresses
            if re.match(r'^[^\s@]+@[^\s@]+\.[^\s@]+$', line_stripped):
                continue
            # Skip empty lines after removing content
            if not line_stripped:
                # Don't add multiple consecutive empty lines
                if cleaned_lines and cleaned_lines[-1].strip():
                    cleaned_lines.append('')
                continue
            cleaned_lines.append(line)
        
        body = '\n'.join(cleaned_lines)
        
        # Clean up excessive whitespace
        body = re.sub(r'\n{3,}', '\n\n', body)  # Max 2 consecutive newlines
        body = re.sub(r'[ \t]+', ' ', body)  # Multiple spaces to single space
        body = re.sub(r' +\n', '\n', body)  # Remove trailing spaces
        body = body.strip()
        
        return body
    
    def save_emails_to_database(
        self,
        emails: List[Dict[str, Any]],
        connected_account_id: str
    ) -> Dict[str, int]:
        """
        Save fetched emails to database.
        
        Args:
            emails: List of email dictionaries from fetch_emails()
            connected_account_id: The ID of the connected Gmail account
            
        Returns:
            Dictionary with 'created' and 'updated' counts
        """
        from .models import Email
        from django.utils.dateparse import parse_datetime
        from datetime import datetime
        
        created_count = 0
        updated_count = 0
        
        for email_data in emails:
            try:
                gmail_id = email_data.get('gmail_id', '')
                if not gmail_id:
                    logger.warning(f"Skipping email without gmail_id: {email_data.get('subject', 'Unknown')}")
                    continue
                
                # Parse date string to datetime
                date_str = email_data.get('date', '')
                date_obj = None
                if date_str:
                    # Try parsing various date formats
                    try:
                        date_obj = parse_datetime(date_str)
                    except:
                        try:
                            from email.utils import parsedate_to_datetime
                            date_obj = parsedate_to_datetime(date_str)
                        except:
                            logger.warning(f"Could not parse date: {date_str}, using current time")
                            date_obj = timezone.now()
                
                if not date_obj:
                    date_obj = timezone.now()
                
                # Get or create email
                email_obj, created = Email.objects.update_or_create(
                    gmail_id=gmail_id,
                    defaults={
                        'thread_id': email_data.get('thread_id', ''),
                        'subject': email_data.get('subject', ''),
                        'from_email': email_data.get('from_email', ''),
                        'to_email': email_data.get('to_email', ''),
                        'date': date_obj,
                        'snippet': email_data.get('snippet', ''),
                        'body': email_data.get('body', ''),
                        'labels': email_data.get('labels', []),
                        'connected_account_id': connected_account_id,
                    }
                )
                
                if created:
                    created_count += 1
                else:
                    updated_count += 1
                    
            except Exception as e:
                logger.error(f"Error saving email {email_data.get('gmail_id', 'unknown')}: {e}")
                continue
        
        logger.info(f"Saved emails: {created_count} created, {updated_count} updated")
        return {
            'created': created_count,
            'updated': updated_count,
            'total': len(emails)
        }

