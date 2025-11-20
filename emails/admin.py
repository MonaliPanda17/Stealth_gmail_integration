from django.contrib import admin
from .models import Email


@admin.register(Email)
class EmailAdmin(admin.ModelAdmin):
    list_display = ('subject', 'from_email', 'to_email', 'date', 'connected_account_id', 'created_at')
    list_filter = ('date', 'created_at', 'connected_account_id', 'labels')
    search_fields = ('subject', 'from_email', 'to_email', 'body', 'snippet', 'gmail_id')
    readonly_fields = ('gmail_id', 'thread_id', 'created_at', 'updated_at')
    date_hierarchy = 'date'
    
    fieldsets = (
        ('Email Information', {
            'fields': ('gmail_id', 'thread_id', 'subject', 'from_email', 'to_email', 'date')
        }),
        ('Content', {
            'fields': ('snippet', 'body')
        }),
        ('Metadata', {
            'fields': ('labels', 'connected_account_id', 'created_at', 'updated_at')
        }),
    )
