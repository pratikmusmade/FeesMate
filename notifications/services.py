"""
Notification services for FeeMate.

This module handles email notifications, template rendering,
and notification queue management.
"""

from django.core.mail import send_mail
from django.utils import timezone
from django.contrib.auth.models import User
from django.conf import settings

from .models import NotificationTemplate, NotificationLog


class NotificationService:
    """Core notification service for sending emails and managing templates."""
    
    @staticmethod
    def queue_notification(event_type, student, invoice=None, payment=None, 
                          approval_request=None, scheduled_for=None, created_by=None):
        """
        Queue a notification for sending.
        
        Args:
            event_type: Type of event (INVOICE_ISSUED, PAYMENT_RECEIVED, etc.)
            student: Student who should receive the notification
            invoice: Related invoice (optional)
            payment: Related payment (optional)  
            approval_request: Related approval request (optional)
            scheduled_for: When to send (default: now)
            created_by: User who triggered the notification
        
        Returns:
            NotificationLog instance or None if no template found
        """
        # Find active template for this event type
        try:
            template = NotificationTemplate.objects.get(
                event_type=event_type,
                channel='EMAIL',
                is_active=True
            )
        except NotificationTemplate.DoesNotExist:
            # No template configured, skip notification
            return None
        
        # Default schedule time
        if scheduled_for is None:
            if template.send_immediately:
                scheduled_for = timezone.now()
            else:
                # Queue for later processing (e.g., 5 minutes from now)
                scheduled_for = timezone.now() + timezone.timedelta(minutes=5)
        
        # Prepare context for template rendering
        context = NotificationService._build_context(
            student=student,
            invoice=invoice,
            payment=payment,
            approval_request=approval_request
        )
        
        # Render subject and body
        try:
            subject = template.render_subject(context)
            body = template.render_body(context)
        except KeyError as e:
            # Template has missing variables, log error
            print(f"Template rendering error for {template.template_code}: Missing variable {e}")
            return None
        
        # Determine recipient email
        recipient_email = student.email
        if not recipient_email:
            # No email configured for student, skip
            return None
        
        # Create notification log
        notification_log = NotificationLog.objects.create(
            template=template,
            student=student,
            invoice=invoice,
            payment=payment,
            approval_request=approval_request,
            channel='EMAIL',
            subject=subject,
            message_body=body,
            recipient_email=recipient_email,
            scheduled_for=scheduled_for,
            created_by=created_by,
            status='PENDING'
        )
        
        # Send immediately if scheduled for now or past
        if scheduled_for <= timezone.now():
            NotificationService.send_notification(notification_log)
        
        return notification_log
    
    @staticmethod
    def send_notification(notification_log):
        """
        Send a queued notification.
        
        Args:
            notification_log: NotificationLog instance to send
        
        Returns:
            bool: True if sent successfully, False otherwise
        """
        if notification_log.status != 'PENDING':
            return False
        
        try:
            # Send email using Django's email backend
            send_mail(
                subject=notification_log.subject,
                message=notification_log.message_body,
                from_email=settings.DEFAULT_FROM_EMAIL if hasattr(settings, 'DEFAULT_FROM_EMAIL') else 'noreply@feemate.local',
                recipient_list=[notification_log.recipient_email],
                fail_silently=False
            )
            
            # Mark as sent
            notification_log.mark_sent()
            return True
            
        except Exception as e:
            # Mark as failed with error reason
            notification_log.mark_failed(str(e))
            return False
    
    @staticmethod
    def send_pending_notifications():
        """
        Send all pending notifications that are scheduled for now or earlier.
        This method can be called by management commands or scheduled tasks.
        
        Returns:
            dict: Stats about sent/failed notifications
        """
        # Get pending notifications scheduled for sending
        pending_notifications = NotificationLog.objects.filter(
            status='PENDING',
            scheduled_for__lte=timezone.now()
        ).order_by('scheduled_for')
        
        stats = {
            'total': pending_notifications.count(),
            'sent': 0,
            'failed': 0
        }
        
        for notification in pending_notifications:
            if NotificationService.send_notification(notification):
                stats['sent'] += 1
            else:
                stats['failed'] += 1
        
        return stats
    
    @staticmethod
    def _build_context(student, invoice=None, payment=None, approval_request=None):
        """
        Build template context dictionary from related objects.
        
        Returns:
            dict: Context variables for template rendering
        """
        context = {
            'student_name': student.full_name,
            'student_roll_no': student.roll_no,
            'student_email': student.email or '',
            'current_date': timezone.now().strftime('%Y-%m-%d'),
        }
        
        if invoice:
            context.update({
                'invoice_number': invoice.invoice_no,
                'invoice_date': invoice.invoice_date.strftime('%Y-%m-%d'),
                'due_date': invoice.due_date.strftime('%Y-%m-%d'),
                'total_amount': str(invoice.total_amount),
                'outstanding_amount': str(invoice.outstanding_amount),
                'currency': invoice.currency,
                'course_name': invoice.enrollment.course.name,
                'course_code': invoice.enrollment.course.course_code,
            })
        
        if payment:
            context.update({
                'payment_amount': str(payment.amount_paid),
                'payment_date': payment.paid_at.strftime('%Y-%m-%d'),
                'receipt_no': payment.receipt_no,
                'payment_mode': payment.get_mode_display(),
            })
        
        if approval_request:
            context.update({
                'requested_amount': str(approval_request.requested_amount),
                'approved_amount': str(approval_request.approved_amount),
                'approval_status': approval_request.get_status_display(),
                'request_reason': approval_request.reason,
            })
            
            if approval_request.decided_by:
                context['decided_by'] = approval_request.decided_by.get_full_name()
            
            if approval_request.decision_comment:
                context['decision_comment'] = approval_request.decision_comment
        
        return context
    
    @staticmethod
    def send_custom_notification(student, subject, message, created_by=None):
        """
        Send a custom notification (not template-based).
        
        Args:
            student: Student to send to
            subject: Email subject
            message: Email body
            created_by: User sending the notification
        
        Returns:
            NotificationLog instance
        """
        if not student.email:
            raise ValueError("Student has no email address configured")
        
        # Create notification log
        notification_log = NotificationLog.objects.create(
            template=None,  # Custom notification
            student=student,
            channel='EMAIL',
            subject=subject,
            message_body=message,
            recipient_email=student.email,
            scheduled_for=timezone.now(),
            created_by=created_by,
            status='PENDING'
        )
        
        # Send immediately
        NotificationService.send_notification(notification_log)
        
        return notification_log
    
    @staticmethod
    def send_bulk_notification(students, subject, message, created_by=None):
        """
        Send a notification to multiple students.
        
        Args:
            students: QuerySet or list of Student objects
            subject: Email subject
            message: Email body
            created_by: User sending the notification
        
        Returns:
            list: List of NotificationLog instances
        """
        notifications = []
        
        for student in students:
            try:
                notification = NotificationService.send_custom_notification(
                    student=student,
                    subject=subject,
                    message=message,
                    created_by=created_by
                )
                notifications.append(notification)
            except ValueError:
                # Skip students without email
                continue
        
        return notifications
    
    @staticmethod
    def create_default_templates():
        """
        Create default notification templates if they don't exist.
        This can be called during initial setup.
        """
        default_templates = [
            {
                'event_type': 'INVOICE_ISSUED',
                'template_code': 'invoice_issued',
                'name': 'Invoice Issued Notification',
                'subject_template': 'New Invoice {invoice_number} - Amount {total_amount}',
                'body_template': '''Dear {student_name},

A new invoice has been issued for your account.

Invoice Details:
- Invoice Number: {invoice_number}
- Date: {invoice_date}
- Due Date: {due_date}
- Course: {course_name} ({course_code})
- Total Amount: {currency} {total_amount}

Please make payment before the due date to avoid late fees.

Thank you,
FeeMate System''',
            },
            {
                'event_type': 'PAYMENT_RECEIVED',
                'template_code': 'payment_received',
                'name': 'Payment Confirmation',
                'subject_template': 'Payment Received - Receipt {receipt_no}',
                'body_template': '''Dear {student_name},

We have received your payment. Thank you!

Payment Details:
- Receipt Number: {receipt_no}
- Amount Paid: {currency} {payment_amount}
- Payment Date: {payment_date}
- Payment Mode: {payment_mode}
- Invoice Number: {invoice_number}

Your current outstanding balance: {currency} {outstanding_amount}

Thank you,
FeeMate System''',
            },
            {
                'event_type': 'APPROVAL_DECISION',
                'template_code': 'approval_decision',
                'name': 'Approval Request Decision',
                'subject_template': 'Payment Approval Request - {approval_status}',
                'body_template': '''Dear {student_name},

Your payment approval request has been {approval_status}.

Request Details:
- Requested Amount: {currency} {requested_amount}
- Approved Amount: {currency} {approved_amount}
- Status: {approval_status}
- Decision By: {decided_by}
- Comments: {decision_comment}

Thank you,
FeeMate System''',
            },
            {
                'event_type': 'REMINDER',
                'template_code': 'payment_reminder',
                'name': 'Payment Reminder',
                'subject_template': 'Payment Reminder - Invoice {invoice_number}',
                'body_template': '''Dear {student_name},

This is a reminder that your invoice is due for payment.

Invoice Details:
- Invoice Number: {invoice_number}
- Due Date: {due_date}
- Outstanding Amount: {currency} {outstanding_amount}
- Course: {course_name}

Please make payment at your earliest convenience.

Thank you,
FeeMate System''',
            },
        ]
        
        created_count = 0
        
        for template_data in default_templates:
            template, created = NotificationTemplate.objects.get_or_create(
                template_code=template_data['template_code'],
                defaults=template_data
            )
            
            if created:
                created_count += 1
        
        return created_count