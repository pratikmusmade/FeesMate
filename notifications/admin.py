from django.contrib import admin
from django.utils.html import format_html
from .models import NotificationTemplate, NotificationLog


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = ['name', 'template_code', 'event_type_badge', 'channel_badge', 'is_active_badge', 'send_immediately', 'created_at']
    list_filter = ['event_type', 'channel', 'is_active', 'send_immediately', 'created_at']
    search_fields = ['name', 'template_code', 'subject_template', 'body_template']
    ordering = ['event_type', 'name']
    readonly_fields = ['id', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Template Information', {
            'fields': ('name', 'template_code', 'event_type', 'channel')
        }),
        ('Template Content', {
            'fields': ('subject_template', 'body_template')
        }),
        ('Configuration', {
            'fields': ('is_active', 'send_immediately')
        }),
        ('System Information', {
            'fields': ('id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def event_type_badge(self, obj):
        colors = {
            'INVOICE_ISSUED': 'primary',
            'PAYMENT_RECEIVED': 'success',
            'APPROVAL_DECISION': 'warning',
            'REMINDER': 'info',
            'OVERDUE': 'danger',
            'WELCOME': 'secondary',
            'GENERAL': 'dark'
        }
        color = colors.get(obj.event_type, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color, obj.get_event_type_display()
        )
    event_type_badge.short_description = "Event Type"
    event_type_badge.admin_order_field = 'event_type'
    
    def channel_badge(self, obj):
        colors = {
            'EMAIL': 'info',
            'SMS': 'warning'
        }
        color = colors.get(obj.channel, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color, obj.channel
        )
    channel_badge.short_description = "Channel"
    channel_badge.admin_order_field = 'channel'
    
    def is_active_badge(self, obj):
        if obj.is_active:
            return format_html('<span class="badge bg-success">ACTIVE</span>')
        return format_html('<span class="badge bg-secondary">INACTIVE</span>')
    is_active_badge.short_description = "Status"


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = ['student_info', 'template_name', 'channel_badge', 'status_badge', 'subject_short', 'scheduled_for', 'sent_at', 'created_at']
    list_filter = ['status', 'channel', 'template__event_type', 'scheduled_for', 'sent_at', 'created_at']
    search_fields = ['student__roll_no', 'student__full_name', 'subject', 'recipient_email', 'template__name']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'sent_at', 'provider_message_id']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Notification Information', {
            'fields': ('template', 'student', 'status', 'channel')
        }),
        ('Recipients', {
            'fields': ('recipient_email', 'recipient_phone')
        }),
        ('Related Objects', {
            'fields': ('invoice', 'payment', 'approval_request'),
            'classes': ('collapse',)
        }),
        ('Message Content', {
            'fields': ('subject', 'message_body')
        }),
        ('Sending Details', {
            'fields': ('scheduled_for', 'sent_at', 'provider_message_id', 'failure_reason')
        }),
        ('System Information', {
            'fields': ('id', 'created_at', 'created_by'),
            'classes': ('collapse',)
        }),
    )
    
    def student_info(self, obj):
        return f"{obj.student.roll_no} - {obj.student.full_name}"
    student_info.short_description = "Student"
    student_info.admin_order_field = 'student__roll_no'
    
    def template_name(self, obj):
        return obj.template.name if obj.template else "Custom"
    template_name.short_description = "Template"
    template_name.admin_order_field = 'template__name'
    
    def status_badge(self, obj):
        colors = {
            'PENDING': 'warning',
            'SENT': 'success',
            'FAILED': 'danger',
            'CANCELLED': 'secondary'
        }
        color = colors.get(obj.status, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = "Status"
    status_badge.admin_order_field = 'status'
    
    def channel_badge(self, obj):
        colors = {
            'EMAIL': 'info',
            'SMS': 'warning'
        }
        color = colors.get(obj.channel, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color, obj.channel
        )
    channel_badge.short_description = "Channel"
    channel_badge.admin_order_field = 'channel'
    
    def subject_short(self, obj):
        return obj.subject[:50] + "..." if len(obj.subject) > 50 else obj.subject
    subject_short.short_description = "Subject"
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'student', 'template', 'invoice', 'payment', 'approval_request', 'created_by'
        )
