"""
Management command to fetch emails from Gmail and save to database.
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from emails.services import ComposioGmailService
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Fetch emails from all connected Gmail accounts and save to database'

    def add_arguments(self, parser):
        parser.add_argument(
            '--max-results',
            type=int,
            default=50,
            help='Maximum number of emails to fetch per account (default: 50)'
        )
        parser.add_argument(
            '--query',
            type=str,
            default=None,
            help='Gmail search query (e.g., "is:unread", "from:example@gmail.com")'
        )
        parser.add_argument(
            '--account-id',
            type=str,
            default=None,
            help='Specific account ID to fetch from (if not provided, fetches from all active accounts)'
        )
        parser.add_argument(
            '--no-save',
            action='store_true',
            help='Skip saving emails to database (default: saves to database)'
        )

    def handle(self, *args, **options):
        max_results = options['max_results']
        query = options['query']
        account_id = options['account_id']
        save_to_db = not options.get('no_save', False)  # Default to True (save), unless --no-save is specified
        
        service = ComposioGmailService()
        
        try:
            # Get accounts to process
            if account_id:
                accounts = service.get_connected_accounts()
                account = next((acc for acc in accounts if acc['id'] == account_id), None)
                if not account:
                    self.stdout.write(
                        self.style.ERROR(f'Account with ID {account_id} not found.')
                    )
                    return
                accounts_to_process = [account]
            else:
                accounts = service.get_connected_accounts()
                # Filter to only active accounts
                accounts_to_process = [
                    acc for acc in accounts 
                    if acc.get('status') == 'ACTIVE'
                ]
                
                if not accounts_to_process:
                    self.stdout.write(
                        self.style.WARNING('No active connected accounts found.')
                    )
                    return
            
            self.stdout.write(
                self.style.SUCCESS(f'Found {len(accounts_to_process)} active account(s) to process.')
            )
            
            total_created = 0
            total_updated = 0
            total_fetched = 0
            
            # Process each account
            for account in accounts_to_process:
                account_id = account['id']
                account_name = account.get('name', 'Unknown')
                
                self.stdout.write(
                    f'\nProcessing account: {account_name} ({account_id})'
                )
                
                try:
                    # Fetch emails
                    self.stdout.write(f'Fetching up to {max_results} emails...')
                    emails = service.fetch_emails(
                        connected_account_id=account_id,
                        max_results=max_results,
                        query=query
                    )
                    
                    total_fetched += len(emails)
                    self.stdout.write(
                        self.style.SUCCESS(f'Fetched {len(emails)} emails')
                    )
                    
                    # Save to database if requested
                    if save_to_db and emails:
                        self.stdout.write('Saving emails to database...')
                        result = service.save_emails_to_database(
                            emails=emails,
                            connected_account_id=account_id
                        )
                        total_created += result['created']
                        total_updated += result['updated']
                        
                        self.stdout.write(
                            self.style.SUCCESS(
                                f'Saved: {result["created"]} created, '
                                f'{result["updated"]} updated'
                            )
                        )
                    elif not save_to_db:
                        self.stdout.write(
                            self.style.WARNING('Skipping database save (--no-save specified)')
                        )
                    
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(
                            f'Error processing account {account_id}: {str(e)}'
                        )
                    )
                    logger.error(f"Error fetching emails for account {account_id}: {e}")
                    continue
            
            # Summary
            self.stdout.write('\n' + '='*50)
            self.stdout.write(self.style.SUCCESS('SUMMARY'))
            self.stdout.write('='*50)
            self.stdout.write(f'Accounts processed: {len(accounts_to_process)}')
            self.stdout.write(f'Total emails fetched: {total_fetched}')
            if save_to_db:
                self.stdout.write(f'Total created: {total_created}')
                self.stdout.write(f'Total updated: {total_updated}')
            self.stdout.write('='*50)
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error: {str(e)}')
            )
            logger.error(f"Error in fetch_emails command: {e}")
            raise

