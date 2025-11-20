"""
Celery tasks for email fetching.
"""
import logging
from celery import shared_task
from django.conf import settings
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from .services import ComposioGmailService
from .models import Email

logger = logging.getLogger(__name__)


@shared_task(name='emails.tasks.fetch_all_accounts_emails')
def fetch_all_accounts_emails():
    """
    Periodic task to fetch emails from all connected Gmail accounts.
    
    This task is scheduled by Celery Beat to run every 60 seconds (as configured in settings.py).
    
    Returns:
        dict: Summary of the fetch operation with counts and errors
    """
    logger.info("Starting periodic email fetch for all accounts")
    
    try:
        service = ComposioGmailService()
        
        # Get all connected accounts
        accounts = service.get_connected_accounts()
        
        if not accounts:
            logger.warning("No connected Gmail accounts found")
            return {
                'success': False,
                'message': 'No connected Gmail accounts found',
                'accounts_processed': 0,
                'total_fetched': 0,
                'total_created': 0,
                'total_updated': 0,
                'errors': []
            }
        
        # Filter to only active accounts
        active_accounts = [acc for acc in accounts if acc.get('status') == 'ACTIVE']
        
        if not active_accounts:
            logger.warning("No active Gmail accounts found")
            # Try with all accounts anyway
            active_accounts = accounts
        
        logger.info(f"Found {len(active_accounts)} account(s) to process")
        
        total_fetched = 0
        total_created = 0
        total_updated = 0
        errors = []
        new_emails = []  # Track new emails for WebSocket
        
        # Fetch emails from each account
        for account in active_accounts:
            account_id = account.get('id')
            account_name = account.get('name', 'Unknown')
            
            try:
                logger.info(f"Fetching emails for account: {account_name} ({account_id})")
                
                # Get max results from settings
                max_results = getattr(settings, 'EMAIL_FETCH_MAX_RESULTS', 50)
                
                # Fetch emails
                emails = service.fetch_emails(
                    connected_account_id=account_id,
                    max_results=max_results,
                    query=None  # Fetch all emails (can be customized)
                )
                
                logger.info(f"Fetched {len(emails)} emails from account {account_name}")
                
                if emails:
                    # Save to database
                    save_result = service.save_emails_to_database(
                        emails=emails,
                        connected_account_id=account_id
                    )
                    
                    total_fetched += len(emails)
                    created = save_result.get('created', 0)
                    updated = save_result.get('updated', 0)
                    total_created += created
                    total_updated += updated
                    
                    # Track newly created emails for WebSocket
                    if created > 0:
                        # Get the most recent emails (newly created)
                        recent_emails = Email.objects.filter(
                            connected_account_id=account_id
                        ).order_by('-created_at')[:created]
                        
                        for email in recent_emails:
                            new_emails.append({
                                'id': email.id,
                                'subject': email.subject,
                                'from_email': email.from_email,
                                'snippet': email.snippet[:100] if email.snippet else '',
                                'date': email.date.isoformat() if email.date else None,
                            })
                    
                    logger.info(
                        f"Account {account_name}: {created} created, {updated} updated"
                    )
                else:
                    logger.info(f"No new emails found for account {account_name}")
                    
            except Exception as e:
                error_msg = f"Error processing account {account_id}: {str(e)}"
                logger.error(error_msg, exc_info=True)
                errors.append({
                    'account_id': account_id,
                    'account_name': account_name,
                    'error': str(e)
                })
        
        # Broadcast updates via WebSocket
        if total_created > 0 or total_updated > 0:
            try:
                channel_layer = get_channel_layer()
                if channel_layer:
                    # Get current total count
                    total_count = Email.objects.count()
                    
                    logger.info(f"Broadcasting WebSocket messages: {total_created} created, {total_updated} updated, total_count={total_count}")
                    
                    # Send count update
                    async_to_sync(channel_layer.group_send)(
                        "emails",
                        {
                            "type": "email_count_update",
                            "count": total_count,
                            "created": total_created,
                            "updated": total_updated,
                        }
                    )
                    logger.info("Sent email_count_update message to WebSocket group")
                    
                    # Send individual new email notifications
                    for email_data in new_emails:
                        async_to_sync(channel_layer.group_send)(
                            "emails",
                            {
                                "type": "new_email",
                                "email": email_data,
                                "count": total_count,
                            }
                        )
                        logger.info(f"Sent new_email message for: {email_data.get('subject', 'No Subject')}")
                    
                    logger.info(f"Successfully broadcasted {len(new_emails)} new email(s) via WebSocket")
                else:
                    logger.warning("Channel layer is None - WebSocket broadcasting skipped")
            except Exception as e:
                logger.error(f"Error broadcasting WebSocket message: {e}", exc_info=True)
        
        result = {
            'success': True,
            'message': f'Processed {len(active_accounts)} account(s)',
            'accounts_processed': len(active_accounts),
            'total_fetched': total_fetched,
            'total_created': total_created,
            'total_updated': total_updated,
            'errors': errors
        }
        
        logger.info(
            f"Email fetch completed: {total_created} created, "
            f"{total_updated} updated, {len(errors)} errors"
        )
        
        return result
        
    except Exception as e:
        error_msg = f"Critical error in fetch_all_accounts_emails: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {
            'success': False,
            'message': error_msg,
            'accounts_processed': 0,
            'total_fetched': 0,
            'total_created': 0,
            'total_updated': 0,
            'errors': [{'error': str(e)}]
        }

