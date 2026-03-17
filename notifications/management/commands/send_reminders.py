from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta

from billing.models import Invoice
from notifications.services import NotificationService


class Command(BaseCommand):
    help = 'Send payment reminders for due and overdue invoices'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days-before',
            type=int,
            default=3,
            help='Send reminder X days before due date (default: 3)'
        )
        parser.add_argument(
            '--days-after',
            type=int,
            default=7,
            help='Send overdue notice X days after due date (default: 7)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be sent without actually sending'
        )

    def handle(self, *args, **options):
        days_before = options['days_before']
        days_after = options['days_after']
        dry_run = options['dry_run']
        
        today = timezone.now().date()
        
        # Calculate target dates
        reminder_date = today + timedelta(days=days_before)
        overdue_date = today - timedelta(days=days_after)
        
        self.stdout.write(f"Processing reminders for {today}")
        self.stdout.write(f"- Upcoming due date: {reminder_date}")
        self.stdout.write(f"- Overdue since: {overdue_date}")
        
        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN MODE - No notifications will be sent"))
        
        # Find invoices due soon (reminder)
        upcoming_invoices = Invoice.objects.filter(
            status__in=['ISSUED', 'PARTIALLY_PAID'],
            due_date=reminder_date,
            outstanding_amount__gt=0
        ).select_related('enrollment__student')
        
        # Find overdue invoices
        overdue_invoices = Invoice.objects.filter(
            status__in=['ISSUED', 'PARTIALLY_PAID'],
            due_date=overdue_date,
            outstanding_amount__gt=0
        ).select_related('enrollment__student')
        
        stats = {
            'upcoming_reminders': 0,
            'overdue_notices': 0,
            'skipped': 0
        }
        
        # Process upcoming reminders
        self.stdout.write(f"\nProcessing {upcoming_invoices.count()} upcoming invoices...")
        for invoice in upcoming_invoices:
            try:
                if not invoice.student.email:
                    self.stdout.write(
                        self.style.WARNING(f"Skipping {invoice.invoice_no}: No email for {invoice.student.roll_no}")
                    )
                    stats['skipped'] += 1
                    continue
                
                if dry_run:
                    self.stdout.write(f"Would send reminder for {invoice.invoice_no} to {invoice.student.email}")
                else:
                    # Queue reminder notification
                    notification = NotificationService.queue_notification(
                        event_type='REMINDER',
                        student=invoice.student,
                        invoice=invoice
                    )
                    
                    if notification:
                        self.stdout.write(f"Queued reminder for {invoice.invoice_no}")
                    else:
                        self.stdout.write(
                            self.style.WARNING(f"No template found for reminder: {invoice.invoice_no}")
                        )
                
                stats['upcoming_reminders'] += 1
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"Error processing {invoice.invoice_no}: {e}")
                )
        
        # Process overdue notices
        self.stdout.write(f"\nProcessing {overdue_invoices.count()} overdue invoices...")
        for invoice in overdue_invoices:
            try:
                if not invoice.student.email:
                    self.stdout.write(
                        self.style.WARNING(f"Skipping {invoice.invoice_no}: No email for {invoice.student.roll_no}")
                    )
                    stats['skipped'] += 1
                    continue
                
                # Check if we already sent an overdue notice for this invoice recently
                from notifications.models import NotificationLog
                recent_overdue = NotificationLog.objects.filter(
                    invoice=invoice,
                    subject__icontains='overdue',
                    created_at__gte=today - timedelta(days=1)
                ).exists()
                
                if recent_overdue:
                    self.stdout.write(f"Skipping {invoice.invoice_no}: Recent overdue notice already sent")
                    continue
                
                if dry_run:
                    self.stdout.write(f"Would send overdue notice for {invoice.invoice_no} to {invoice.student.email}")
                else:
                    # Send custom overdue notice (using REMINDER template but with different subject)
                    context = {
                        'student_name': invoice.student.full_name,
                        'invoice_number': invoice.invoice_no,
                        'due_date': invoice.due_date.strftime('%Y-%m-%d'),
                        'outstanding_amount': str(invoice.outstanding_amount),
                        'currency': invoice.currency,
                        'course_name': invoice.enrollment.course.name,
                        'days_overdue': (today - invoice.due_date).days,
                    }
                    
                    subject = f"OVERDUE NOTICE - Invoice {invoice.invoice_no} (Due: {invoice.due_date})"
                    message = f"""Dear {context['student_name']},

This is an OVERDUE NOTICE for your unpaid invoice.

Invoice Details:
- Invoice Number: {context['invoice_number']}
- Due Date: {context['due_date']} ({context['days_overdue']} days ago)
- Outstanding Amount: {context['currency']} {context['outstanding_amount']}
- Course: {context['course_name']}

Please make immediate payment to avoid additional penalties.

Thank you,
FeeMate System"""
                    
                    notification = NotificationService.send_custom_notification(
                        student=invoice.student,
                        subject=subject,
                        message=message
                    )
                    
                    self.stdout.write(f"Sent overdue notice for {invoice.invoice_no}")
                
                stats['overdue_notices'] += 1
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"Error processing overdue {invoice.invoice_no}: {e}")
                )
        
        # Send any queued notifications
        if not dry_run:
            self.stdout.write("\nProcessing notification queue...")
            queue_stats = NotificationService.send_pending_notifications()
            self.stdout.write(f"Sent: {queue_stats['sent']}, Failed: {queue_stats['failed']}")
        
        # Summary
        self.stdout.write(
            self.style.SUCCESS(
                f"\nReminder processing complete!\n"
                f"- Upcoming reminders: {stats['upcoming_reminders']}\n"
                f"- Overdue notices: {stats['overdue_notices']}\n"
                f"- Skipped (no email): {stats['skipped']}"
            )
        )
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING("This was a dry run. Use without --dry-run to actually send notifications.")
            )