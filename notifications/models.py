import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class NotificationTemplate(models.Model):
    """Email/SMS notification templates."""
    
    EVENT_TYPE_CHOICES = [
        ('INVOICE_ISSUED', 'Invoice Issued'),
        ('PAYMENT_RECEIVED', 'Payment Received'),
        ('APPROVAL_DECISION', 'Approval Decision'),
        ('REMINDER', 'Payment Reminder'),
        ('OVERDUE', 'Overdue Notice'),
        ('WELCOME', 'Welcome Message'),
        ('GENERAL', 'General Notification'),
    ]
    
    CHANNEL_CHOICES = [
        ('EMAIL', 'Email'),
        ('SMS', 'SMS (Mocked)'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_type = models.CharField(max_length=20, choices=EVENT_TYPE_CHOICES)
    channel = models.CharField(max_length=10, choices=CHANNEL_CHOICES, default='EMAIL')
    template_code = models.CharField(max_length=100, unique=True, help_text="Unique template identifier")
    
    # Template content
    name = models.CharField(max_length=200, help_text="Template name for admin reference")
    subject_template = models.CharField(max_length=500, help_text="Subject with variables like {student_name}")
    body_template = models.TextField(help_text="Body content with variables")
    
    # Configuration
    is_active = models.BooleanField(default=True)
    send_immediately = models.BooleanField(default=True, help_text="Send immediately or queue for later")
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['event_type', 'channel']
        indexes = [
            models.Index(fields=['event_type', 'channel']),
            models.Index(fields=['template_code']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.get_event_type_display()} - {self.channel})"
    
    def render_subject(self, context):
        """Render subject template with context variables."""
        return self.subject_template.format(**context)
    
    def render_body(self, context):
        """Render body template with context variables."""
        return self.body_template.format(**context)


class NotificationLog(models.Model):
    """Log of all notifications sent."""
    
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('SENT', 'Sent'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    template = models.ForeignKey(
        NotificationTemplate,
        on_delete=models.SET_NULL,
        null=True,
        related_name='logs'
    )
    
    # Recipients and content
    student = models.ForeignKey(
        'students.Student',
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    recipient_email = models.EmailField(blank=True, null=True)
    recipient_phone = models.CharField(max_length=20, blank=True, null=True)
    
    # Related objects (optional context)
    invoice = models.ForeignKey(
        'billing.Invoice',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notifications'
    )
    payment = models.ForeignKey(
        'billing.Payment',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notifications'
    )
    approval_request = models.ForeignKey(
        'billing.PaymentApprovalRequest',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notifications'
    )
    
    # Message content (rendered)
    channel = models.CharField(max_length=10, choices=NotificationTemplate.CHANNEL_CHOICES)
    subject = models.CharField(max_length=500)
    message_body = models.TextField()
    
    # Sending details
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    scheduled_for = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(blank=True, null=True)
    
    # Provider details
    provider_message_id = models.CharField(max_length=200, blank=True, null=True)
    failure_reason = models.TextField(blank=True, null=True)
    
    # Tracking
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sent_notifications'
    )
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['scheduled_for']),
            models.Index(fields=['student']),
            models.Index(fields=['channel']),
        ]
    
    def __str__(self):
        return f"{self.channel} to {self.student.roll_no} - {self.subject[:50]}"
    
    def mark_sent(self, provider_message_id=None):
        """Mark notification as sent."""
        self.status = 'SENT'
        self.sent_at = timezone.now()
        if provider_message_id:
            self.provider_message_id = provider_message_id
        self.save(update_fields=['status', 'sent_at', 'provider_message_id'])
    
    def mark_failed(self, reason):
        """Mark notification as failed."""
        self.status = 'FAILED'
        self.failure_reason = reason
        self.save(update_fields=['status', 'failure_reason'])
