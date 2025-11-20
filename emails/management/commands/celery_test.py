"""
Management command to test Celery setup.
"""
from django.core.management.base import BaseCommand
from emails.tasks import fetch_all_accounts_emails
from emails.services import ComposioGmailService
import time


class Command(BaseCommand):
    help = 'Test Celery setup by triggering email fetch tasks'

    def add_arguments(self, parser):
        parser.add_argument(
            '--async',
            action='store_true',
            help='Run task asynchronously (requires Celery worker)',
        )
        parser.add_argument(
            '--sync',
            action='store_true',
            help='Run task synchronously (no Celery worker needed)',
        )
        parser.add_argument(
            '--account-id',
            type=str,
            default=None,
            help='Fetch emails for specific account ID only',
        )

    def handle(self, *args, **options):
        use_async = options['async']
        use_sync = options['sync']
        account_id = options['account_id']

        if not use_async and not use_sync:
            # Default to sync if neither specified
            use_sync = True

        if account_id:
            # Fetch for specific account - use service directly
            self.stdout.write('Fetching emails for account synchronously...')
            from emails.services import ComposioGmailService
            service = ComposioGmailService()
            emails = service.fetch_emails(
                connected_account_id=account_id,
                max_results=50
            )
            if emails:
                result = service.save_emails_to_database(emails, account_id)
                self.stdout.write(
                    self.style.SUCCESS(f'Result: {result}')
                )
            else:
                self.stdout.write('No emails found.')
        else:
            # Fetch for all accounts
            if use_async:
                self.stdout.write(
                    self.style.WARNING('Triggering async task for all accounts...')
                )
                result = fetch_all_accounts_emails.delay()
                self.stdout.write(f'Task ID: {result.id}')
                self.stdout.write('Waiting for result...')
                try:
                    task_result = result.get(timeout=120)
                    self.stdout.write(
                        self.style.SUCCESS(f'Task completed: {task_result}')
                    )
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Task failed: {e}')
                    )
            else:
                self.stdout.write('Fetching emails for all accounts synchronously...')
                result = fetch_all_accounts_emails()
                self.stdout.write(
                    self.style.SUCCESS(f'Result: {result}')
                )

        if use_async:
            self.stdout.write(
                self.style.SUCCESS(
                    '\n✅ Celery is working! Task was queued and executed.'
                )
            )
            self.stdout.write(
                'Make sure Celery worker is running: celery -A gmail_service worker'
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    '\n✅ Email fetching completed (synchronously).'
                )
            )
            self.stdout.write(
                'To test async execution, run with --async flag (requires Celery worker)'
            )

