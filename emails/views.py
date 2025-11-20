"""
Views for Gmail connection and management.
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.core.paginator import Paginator
from django.views.decorators.csrf import csrf_exempt
from django.middleware.csrf import get_token
from django.views.decorators.http import require_http_methods
from django.db.models import Q
import json
import logging

from .services import ComposioGmailService
from .models import Email

logger = logging.getLogger(__name__)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def connect_gmail(request):
    """
    Connect a Gmail account via Composio.
    GET: Show connection page
    POST: Initiate connection
    """
    service = ComposioGmailService()
    
    if request.method == 'POST':
        try:
            connection_info = service.connect_gmail_account()
            return JsonResponse({
                'success': True,
                'connection_id': connection_info['id'],
                'redirect_url': connection_info['redirect_url'],
                'status': connection_info['status'],
            })
        except ValueError as e:
            # Handle OAuth client errors with helpful message
            logger.error(f"Error connecting Gmail: {e}")
            error_msg = str(e)
            return JsonResponse({
                'success': False,
                'error': error_msg,
                'help': 'Please check your Composio dashboard for a valid Gmail auth config ID and add it to your .env file as GMAIL_AUTH_CONFIG_ID=your-id'
            }, status=500)
        except Exception as e:
            logger.error(f"Error connecting Gmail: {e}")
            return JsonResponse({
                'success': False,
                'error': str(e),
                'help': 'Check your Composio API key and auth config ID in settings'
            }, status=500)
    
    # GET: Show connection page
    return render(request, 'emails/connect.html')


@require_http_methods(["GET"])
def connection_status(request, connection_id):
    """
    Check the status of a Gmail connection.
    """
    service = ComposioGmailService()
    
    try:
        status_info = service.check_connection_status(connection_id)
        return JsonResponse({
            'success': True,
            'status': status_info['status'],
            'connection_id': status_info['id'],
        })
    except Exception as e:
        logger.error(f"Error checking connection status: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@require_http_methods(["GET"])
def list_connected_accounts(request):
    """
    List all connected Gmail accounts.
    """
    service = ComposioGmailService()
    
    try:
        accounts = service.get_connected_accounts()
        return JsonResponse({
            'success': True,
            'accounts': accounts,
        })
    except Exception as e:
        logger.error(f"Error listing connected accounts: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@require_http_methods(["GET"])
def get_first_user(request):
    """
    Get the first connected Gmail account.
    Returns the first active account if available.
    """
    service = ComposioGmailService()
    
    try:
        accounts = service.get_connected_accounts()
        
        if not accounts:
            return JsonResponse({
                'success': False,
                'error': 'No connected Gmail accounts found. Please connect an account first.',
                'message': 'Visit http://127.0.0.1:8000/api/connect/ to connect your Gmail account',
                'account': None
            }, status=404)
        
        # Get the first active account, or first account if none are active
        first_account = None
        for account in accounts:
            if account.get('status') == 'ACTIVE':
                first_account = account
                break
        
        # If no active account, return the first one anyway
        if not first_account:
            first_account = accounts[0]
        
        return JsonResponse({
            'success': True,
            'account': first_account,
        })
    except Exception as e:
        logger.error(f"Error getting first user: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'message': 'An error occurred while fetching connected accounts. Please check the logs.',
            'account': None
        }, status=500)


@require_http_methods(["GET"])
def fetch_emails(request, account_id=None):
    """
    Fetch emails from a connected Gmail account.
    
    Query parameters:
    - max_results: Maximum number of emails to fetch (default: 50)
    - query: Gmail search query (e.g., "is:unread", "from:example@gmail.com")
    
    If account_id is not provided, uses the first connected account.
    """
    service = ComposioGmailService()
    account_name = None
    
    try:
        # Get account ID if not provided
        if not account_id:
            accounts = service.get_connected_accounts()
            if not accounts:
                return JsonResponse({
                    'success': False,
                    'error': 'No connected Gmail accounts found. Please connect an account first.',
                    'message': 'Visit http://127.0.0.1:8000/api/connect/ to connect your Gmail account',
                    'account_id': None,
                    'emails': []
                }, status=404)
            
            # Use first active account, or first account if none are active
            account = None
            for acc in accounts:
                if acc.get('status') == 'ACTIVE':
                    account = acc
                    break
            if not account:
                account = accounts[0]
            
            account_id = account['id']
            account_name = account.get('name', 'Unknown')
        else:
            # Verify account exists
            accounts = service.get_connected_accounts()
            account = next((acc for acc in accounts if acc['id'] == account_id), None)
            if not account:
                return JsonResponse({
                    'success': False,
                    'error': f'Account with ID {account_id} not found.',
                    'account_id': account_id,
                    'emails': []
                }, status=404)
            account_name = account.get('name', 'Unknown')
        
        # Get query parameters
        max_results = int(request.GET.get('max_results', 50))
        query = request.GET.get('query', None)
        save_to_db = request.GET.get('save', 'false').lower() == 'true'
        
        # Validate max_results
        if max_results < 1 or max_results > 500:
            return JsonResponse({
                'success': False,
                'error': 'max_results must be between 1 and 500',
                'account_id': account_id,
                'emails': []
            }, status=400)
        
        # Fetch emails
        logger.info(f"Fetching emails for account {account_id} (max_results={max_results}, query={query}, save_to_db={save_to_db})")
        emails = service.fetch_emails(
            connected_account_id=account_id,
            max_results=max_results,
            query=query
        )
        
        # Optionally save to database
        save_result = None
        if save_to_db and emails:
            try:
                save_result = service.save_emails_to_database(
                    emails=emails,
                    connected_account_id=account_id
                )
                logger.info(f"Saved emails to database: {save_result}")
            except Exception as e:
                logger.error(f"Error saving emails to database: {e}")
                # Continue even if save fails
        
        response_data = {
            'success': True,
            'account_id': account_id,
            'account_name': account_name,
            'count': len(emails),
            'max_results': max_results,
            'query': query,
            'emails': emails,
        }
        
        if save_result:
            response_data['save_result'] = save_result
        
        return JsonResponse(response_data)
        
    except ValueError as e:
        logger.error(f"Value error fetching emails: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'account_id': account_id,
            'emails': []
        }, status=400)
    except Exception as e:
        logger.error(f"Error fetching emails: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return JsonResponse({
            'success': False,
            'error': str(e),
            'account_id': account_id,
            'emails': []
        }, status=500)


@require_http_methods(["GET"])
def view_emails(request, account_id=None):
    """
    Display emails from database (stored by Celery) in a structured HTML view.
    
    Shows emails that have been fetched and stored by the Celery periodic task.
    Auto-updates when new emails are fetched.
    
    IMPORTANT: Shows ALL emails from database, regardless of account ID.
    This avoids issues with Composio account IDs changing.
    
    Query parameters:
    - max_results: Maximum number of emails to display (default: 50)
    - query: Search query for filtering (searches in subject, from, to, body)
    - account_id: Optional - filter by connected account ID (if provided)
    """
    service = ComposioGmailService()
    
    try:
        # Get query parameters
        max_results = int(request.GET.get('max_results', 50))
        search_query = request.GET.get('query', None)
        
        # Get account info for display (optional)
        account_name = None
        if account_id:
            try:
                accounts = service.get_connected_accounts()
                account = next((acc for acc in accounts if acc.get('id') == account_id), None)
                if account:
                    account_name = account.get('name', 'Unknown')
            except:
                pass
        
        # Start with ALL emails from database (not filtered by account_id)
        # This avoids issues with Composio account IDs changing
        emails_qs = Email.objects.all()
        
        # Optionally filter by account_id if explicitly provided
        if account_id:
            emails_qs = emails_qs.filter(connected_account_id=account_id)
        
        # Apply search filter if provided
        if search_query:
            emails_qs = emails_qs.filter(
                Q(subject__icontains=search_query) |
                Q(from_email__icontains=search_query) |
                Q(to_email__icontains=search_query) |
                Q(body__icontains=search_query) |
                Q(snippet__icontains=search_query)
            )
        
        # Get most recent emails (sorted by created_at first to ensure newest saved emails appear first)
        # Then by date as secondary sort
        # This ensures emails just saved by Celery appear at the top
        emails_qs = emails_qs.order_by('-created_at', '-date')[:max_results]
        
        # Get total counts for auto-refresh
        total_emails_in_db = Email.objects.count()
        total_for_account = Email.objects.filter(connected_account_id=account_id).count() if account_id else total_emails_in_db
        
        # Get the most recent email's timestamp for auto-refresh detection
        most_recent_email = Email.objects.all().order_by('-created_at').first()
        last_email_timestamp = None
        if most_recent_email and most_recent_email.created_at:
            last_email_timestamp = most_recent_email.created_at.isoformat()
        
        # Convert to dict format for template compatibility
        emails = []
        for email in emails_qs:
            # Format date for display (RFC 2822 format for consistency)
            date_str = ''
            if email.date:
                try:
                    from email.utils import formatdate
                    # Convert datetime to timestamp then to RFC 2822
                    timestamp = email.date.timestamp()
                    date_str = formatdate(timestamp, localtime=False)
                except:
                    # Fallback to ISO format
                    date_str = email.date.isoformat()
            
            emails.append({
                'gmail_id': email.gmail_id,
                'thread_id': email.thread_id,
                'subject': email.subject,
                'from_email': email.from_email,
                'to_email': email.to_email,
                'date': date_str,
                'snippet': email.snippet,
                'body': email.body,
                'labels': email.labels or [],
            })
        
        logger.info(f"Displaying {len(emails)} emails from database (showing all emails, not filtered by account)")
        
        # Prepare message if no emails
        no_emails_message = None
        if len(emails) == 0:
            if total_emails_in_db == 0:
                no_emails_message = "No emails in database. Make sure Celery is running and fetching emails."
            elif search_query:
                no_emails_message = f"No emails match your search query '{search_query}'. Try a different search or clear the filter."
            else:
                no_emails_message = "No emails found. Make sure Celery is running and fetching emails."
        
        return render(request, 'emails/view_emails.html', {
            'emails': emails,
            'account_id': account_id,  # May be None - showing all emails
            'account_name': account_name or 'All Accounts',
            'count': len(emails),
            'max_results': max_results,
            'query': search_query,
            'error': None,
            'source': 'database',
            'total_emails_in_db': total_emails_in_db,
            'total_for_account': total_for_account,
            'no_emails_message': no_emails_message,
            'last_email_timestamp': last_email_timestamp,  # For auto-refresh detection
        })
        
    except ValueError as e:
        logger.error(f"Value error fetching emails: {e}")
        return render(request, 'emails/view_emails.html', {
            'error': str(e),
            'emails': [],
            'account_id': account_id,
            'account_name': None,
            'count': 0,
            'total_emails_in_db': Email.objects.count(),
        })
    except Exception as e:
        logger.error(f"Error fetching emails: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return render(request, 'emails/view_emails.html', {
            'error': str(e),
            'emails': [],
            'account_id': account_id,
            'account_name': None,
            'count': 0,
            'total_emails_in_db': Email.objects.count(),
        })


@require_http_methods(["GET"])
def list_emails(request):
    """
    List all stored emails with pagination and filtering.
    
    Query parameters:
    - page: Page number (default: 1)
    - per_page: Items per page (default: 20, max: 100)
    - account_id: Filter by connected account ID
    - search: Search in subject, from_email, to_email, body
    - from_email: Filter by sender
    - label: Filter by label (e.g., UNREAD, IMPORTANT)
    - date_from: Filter emails from this date (YYYY-MM-DD)
    - date_to: Filter emails to this date (YYYY-MM-DD)
    """
    try:
        # Get query parameters
        page = int(request.GET.get('page', 1))
        per_page = min(int(request.GET.get('per_page', 20)), 100)
        account_id = request.GET.get('account_id', None)
        search = request.GET.get('search', None)
        from_email = request.GET.get('from_email', None)
        label = request.GET.get('label', None)
        date_from = request.GET.get('date_from', None)
        date_to = request.GET.get('date_to', None)
        
        # Start with all emails
        emails = Email.objects.all()
        
        # Apply filters
        if account_id:
            emails = emails.filter(connected_account_id=account_id)
        
        if search:
            emails = emails.filter(
                Q(subject__icontains=search) |
                Q(from_email__icontains=search) |
                Q(to_email__icontains=search) |
                Q(body__icontains=search) |
                Q(snippet__icontains=search)
            )
        
        if from_email:
            emails = emails.filter(from_email__icontains=from_email)
        
        if label:
            # SQLite doesn't support contains lookup on JSONField
            # Check database backend and use appropriate method
            from django.db import connection
            if 'sqlite' in connection.vendor:
                # For SQLite, filter in Python
                email_list = list(emails)
                filtered_emails = [e for e in email_list if label in (e.labels or [])]
                emails = Email.objects.filter(id__in=[e.id for e in filtered_emails])
            else:
                # For PostgreSQL/MySQL, use contains lookup
                emails = emails.filter(labels__contains=[label])
        
        if date_from:
            from datetime import datetime
            try:
                date_from_obj = datetime.strptime(date_from, '%Y-%m-%d')
                emails = emails.filter(date__gte=date_from_obj)
            except ValueError:
                pass
        
        if date_to:
            from datetime import datetime
            try:
                date_to_obj = datetime.strptime(date_to, '%Y-%m-%d')
                emails = emails.filter(date__lte=date_to_obj)
            except ValueError:
                pass
        
        # Paginate
        paginator = Paginator(emails, per_page)
        page_obj = paginator.get_page(page)
        
        # Serialize emails
        emails_data = []
        for email in page_obj:
            emails_data.append({
                'id': email.id,
                'gmail_id': email.gmail_id,
                'thread_id': email.thread_id,
                'subject': email.subject,
                'from_email': email.from_email,
                'to_email': email.to_email,
                'date': email.date.isoformat() if email.date else None,
                'snippet': email.snippet,
                'body': email.body[:500] if email.body else '',  # Truncate for list view
                'labels': email.labels,
                'connected_account_id': email.connected_account_id,
                'created_at': email.created_at.isoformat() if email.created_at else None,
                'updated_at': email.updated_at.isoformat() if email.updated_at else None,
            })
        
        return JsonResponse({
            'success': True,
            'count': paginator.count,
            'page': page,
            'per_page': per_page,
            'total_pages': paginator.num_pages,
            'has_next': page_obj.has_next(),
            'has_previous': page_obj.has_previous(),
            'emails': emails_data,
        })
        
    except Exception as e:
        logger.error(f"Error listing emails: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return JsonResponse({
            'success': False,
            'error': str(e),
            'emails': []
        }, status=500)


@require_http_methods(["GET"])
def email_detail(request, email_id):
    """
    Get details of a single stored email.
    """
    try:
        email = get_object_or_404(Email, id=email_id)
        
        return JsonResponse({
            'success': True,
            'email': {
                'id': email.id,
                'gmail_id': email.gmail_id,
                'thread_id': email.thread_id,
                'subject': email.subject,
                'from_email': email.from_email,
                'to_email': email.to_email,
                'date': email.date.isoformat() if email.date else None,
                'snippet': email.snippet,
                'body': email.body,
                'labels': email.labels,
                'connected_account_id': email.connected_account_id,
                'created_at': email.created_at.isoformat() if email.created_at else None,
                'updated_at': email.updated_at.isoformat() if email.updated_at else None,
            }
        })
        
    except Exception as e:
        from django.http import Http404
        if isinstance(e, Http404):
            return JsonResponse({
            'success': False,
            'error': f'Email with ID {email_id} not found.'
        }, status=404)
        logger.error(f"Error getting email detail: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def list_emails_html(request):
    """
    HTML view for listing stored emails.
    
    POST: Manually trigger email fetch from Celery
    """
    # Handle manual fetch trigger
    if request.method == 'POST':
        from .tasks import fetch_all_accounts_emails
        try:
            # Trigger async task
            result = fetch_all_accounts_emails.delay()
            return JsonResponse({
                'success': True,
                'message': 'Email fetch task triggered',
                'task_id': result.id
            })
        except Exception as e:
            logger.error(f"Error triggering email fetch: {e}")
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)
    
    try:
        # Get query parameters
        page = int(request.GET.get('page', 1))
        per_page = min(int(request.GET.get('per_page', 20)), 100)
        account_id = request.GET.get('account_id', None)
        search = request.GET.get('search', None)
        from_email = request.GET.get('from_email', None)
        label = request.GET.get('label', None)
        
        # Start with all emails
        emails = Email.objects.all()
        
        # Apply filters
        if account_id:
            emails = emails.filter(connected_account_id=account_id)
        
        if search:
            emails = emails.filter(
                Q(subject__icontains=search) |
                Q(from_email__icontains=search) |
                Q(to_email__icontains=search) |
                Q(body__icontains=search)
            )
        
        if from_email:
            emails = emails.filter(from_email__icontains=from_email)
        
        if label:
            try:
                emails = emails.filter(labels__contains=[label])
            except Exception:
                # SQLite doesn't support contains lookup on JSONField
                # Filter in Python instead
                email_list = list(emails)
                emails = [e for e in email_list if label in (e.labels or [])]
                emails = Email.objects.filter(id__in=[e.id for e in emails])
        
        # Paginate
        paginator = Paginator(emails, per_page)
        page_obj = paginator.get_page(page)
        
        return render(request, 'emails/list.html', {
            'emails': page_obj,
            'page_obj': page_obj,
            'paginator': paginator,
            'account_id': account_id,
            'search': search,
            'from_email': from_email,
            'label': label,
            'per_page': per_page,
        })
        
    except Exception as e:
        logger.error(f"Error listing emails HTML: {e}")
        from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
        empty_emails = Email.objects.none()
        paginator = Paginator(empty_emails, 20)
        page_obj = paginator.get_page(1)
        return render(request, 'emails/list.html', {
            'error': str(e),
            'emails': page_obj,
            'page_obj': page_obj,
            'paginator': paginator,
        })


@require_http_methods(["GET"])
def email_detail_html(request, email_id):
    """
    HTML view for email detail.
    """
    try:
        email = get_object_or_404(Email, id=email_id)
        
        return render(request, 'emails/detail.html', {
            'email': email,
        })
        
    except Exception as e:
        from django.http import Http404
        if isinstance(e, Http404):
            return render(request, 'emails/detail.html', {
                'error': f'Email with ID {email_id} not found.',
            }, status=404)
        logger.error(f"Error getting email detail HTML: {e}")
        return render(request, 'emails/detail.html', {
            'error': str(e),
        }, status=500)

