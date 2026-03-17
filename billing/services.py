"""
Billing services for FeeMate.

This module contains business logic for invoice and payment processing,
implementing the state machine rules and transaction safety.
"""

from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from .models import (
    Invoice, InvoiceLine, Payment, PaymentApprovalRequest, 
    ApprovalAction, Discount, InvoiceDiscount, FeeItem
)


class BillingService:
    """Core billing business logic service."""
    
    @staticmethod
    def recalc_invoice(invoice):
        """
        Recalculate invoice totals from invoice lines and payments.
        This should be called after any changes to lines or payments.
        """
        with transaction.atomic():
            # Calculate total from all invoice lines
            total_amount = sum(
                line.line_total for line in invoice.lines.all()
            )
            
            # Calculate paid amount from approved payments
            paid_amount = sum(
                payment.amount_paid 
                for payment in invoice.payments.filter(status='APPROVED')
            )
            
            # Calculate outstanding amount
            outstanding_amount = total_amount - paid_amount
            
            # Update invoice
            invoice.total_amount = total_amount
            invoice.paid_amount = paid_amount  
            invoice.outstanding_amount = outstanding_amount
            
            # Update status based on payment
            if paid_amount == Decimal('0.00'):
                if invoice.status not in ['DRAFT', 'CANCELLED']:
                    invoice.status = 'ISSUED'
            elif paid_amount >= total_amount:
                invoice.status = 'PAID'
            elif paid_amount > Decimal('0.00'):
                invoice.status = 'PARTIALLY_PAID'
                
            invoice.save(update_fields=[
                'total_amount', 'paid_amount', 'outstanding_amount', 'status'
            ])
            
            return invoice
    
    @staticmethod
    def issue_invoice(invoice, user):
        """
        Issue a draft invoice (DRAFT -> ISSUED).
        This freezes the invoice content and makes it payable.
        """
        if invoice.status != 'DRAFT':
            raise ValidationError(f"Cannot issue invoice in {invoice.status} status")
        
        with transaction.atomic():
            # Update status and timestamp
            invoice.status = 'ISSUED'
            invoice.issued_at = timezone.now()
            invoice.save(update_fields=['status', 'issued_at'])
            
            # Recalculate totals
            BillingService.recalc_invoice(invoice)
            
            # Queue notification
            from notifications.services import NotificationService
            NotificationService.queue_notification(
                event_type='INVOICE_ISSUED',
                student=invoice.student,
                invoice=invoice
            )
            
            return invoice
    
    @staticmethod
    def add_invoice_line(invoice, fee_item=None, description=None, amount=None, 
                        quantity=1, line_type='FEE', is_manual=False, created_by=None):
        """
        Add a line item to an invoice.
        For issued invoices, only allow adding new lines (no editing existing ones).
        """
        if invoice.status == 'CANCELLED':
            raise ValidationError("Cannot add lines to cancelled invoice")
        
        # Validate required fields
        if not description:
            if fee_item:
                description = fee_item.name
            else:
                raise ValidationError("Description is required when no fee_item provided")
        
        if amount is None:
            raise ValidationError("Amount is required")
        
        with transaction.atomic():
            # Create invoice line
            line = InvoiceLine.objects.create(
                invoice=invoice,
                fee_item=fee_item,
                description=description,
                amount=amount,
                quantity=quantity,
                line_type=line_type,
                is_manual=is_manual,
                created_by=created_by
            )
            
            # Recalculate invoice totals
            BillingService.recalc_invoice(invoice)
            
            return line
    
    @staticmethod
    def add_penalty(invoice, amount, reason, user):
        """
        Add a manual penalty to an invoice.
        Only ACCOUNTANT role can add penalties.
        """
        if not user.groups.filter(name__in=['ADMIN', 'ACCOUNTANT']).exists():
            raise ValidationError("Only accountants can add penalties")
        
        if amount <= 0:
            raise ValidationError("Penalty amount must be positive")
        
        return BillingService.add_invoice_line(
            invoice=invoice,
            description=f"Penalty: {reason}",
            amount=amount,
            line_type='PENALTY',
            is_manual=True,
            created_by=user
        )
    
    @staticmethod
    def apply_discount(invoice, discount_id, user):
        """
        Apply a discount to an invoice.
        Creates InvoiceDiscount record and negative InvoiceLine.
        """
        try:
            discount = Discount.objects.get(id=discount_id)
        except Discount.DoesNotExist:
            raise ValidationError("Invalid discount")
        
        if not discount.is_valid:
            raise ValidationError("Discount is not valid or active")
        
        # Check if discount already applied
        if InvoiceDiscount.objects.filter(invoice=invoice, discount=discount).exists():
            raise ValidationError("Discount already applied to this invoice")
        
        with transaction.atomic():
            # Calculate discount amount
            base_amount = invoice.total_amount
            discount_amount = discount.calculate_discount_amount(base_amount)
            
            if discount_amount <= 0:
                raise ValidationError("No discount applicable")
            
            # Create InvoiceDiscount record
            invoice_discount = InvoiceDiscount.objects.create(
                invoice=invoice,
                discount=discount,
                applied_amount=discount_amount,
                status='APPROVED' if not discount.requires_approval else 'PENDING',
                approved_by=user if not discount.requires_approval else None
            )
            
            # If approved immediately, the signal will create the invoice line
            # Recalculate totals
            BillingService.recalc_invoice(invoice)
            
            return invoice_discount
    
    @staticmethod 
    def create_payment(invoice, amount, mode, receipt_no, approval_request_id=None, 
                      user=None, reference_no=None, paid_at=None, notes=None):
        """
        Create a payment against an invoice.
        Handles approval requirements and updates invoice status.
        """
        if invoice.status not in ['ISSUED', 'PARTIALLY_PAID']:
            raise ValidationError(f"Cannot create payment for invoice in {invoice.status} status")
        
        if amount <= 0:
            raise ValidationError("Payment amount must be positive")
        
        if amount > invoice.outstanding_amount:
            raise ValidationError("Payment amount exceeds outstanding balance")
        
        # Default paid_at to now if not provided
        if paid_at is None:
            paid_at = timezone.now()
        
        approval_request = None
        
        # Check if approval is required
        if amount < invoice.min_pay_without_approval:
            if not approval_request_id:
                raise ValidationError(
                    f"Payment of {amount} requires approval "
                    f"(threshold: {invoice.min_pay_without_approval})"
                )
            
            try:
                approval_request = PaymentApprovalRequest.objects.get(id=approval_request_id)
            except PaymentApprovalRequest.DoesNotExist:
                raise ValidationError("Invalid approval request")
            
            if not approval_request.can_be_used_for_payment(amount):
                raise ValidationError("Approval request is invalid, expired, or has insufficient remaining amount")
        
        with transaction.atomic():
            # Create payment
            payment = Payment.objects.create(
                invoice=invoice,
                approval_request=approval_request,
                receipt_no=receipt_no,
                amount_paid=amount,
                mode=mode,
                reference_no=reference_no,
                status='APPROVED',
                collected_by=user,
                paid_at=paid_at,
                notes=notes
            )
            
            # Update approval request used amount
            if approval_request:
                approval_request.used_amount += amount
                approval_request.save(update_fields=['used_amount'])
                
                # Create approval action
                ApprovalAction.objects.create(
                    approval_request=approval_request,
                    actor_user=user,
                    action='USED',
                    comment=f"Used for payment {receipt_no}: {amount}"
                )
            
            # Recalculate invoice totals and update status
            BillingService.recalc_invoice(invoice)
            
            # Queue payment confirmation notification
            from notifications.services import NotificationService
            NotificationService.queue_notification(
                event_type='PAYMENT_RECEIVED',
                student=invoice.student,
                invoice=invoice,
                payment=payment
            )
            
            return payment
    
    @staticmethod
    def cancel_invoice(invoice, user):
        """
        Cancel an invoice if no approved payments exist.
        """
        if not invoice.can_be_cancelled():
            raise ValidationError("Cannot cancel invoice with approved payments")
        
        with transaction.atomic():
            invoice.status = 'CANCELLED'
            invoice.save(update_fields=['status'])
            
            return invoice


class ApprovalService:
    """Service for handling payment approval requests."""
    
    @staticmethod
    def create_approval_request(invoice, student, requested_amount, reason, valid_hours=72):
        """
        Create a payment approval request.
        """
        if requested_amount <= 0:
            raise ValidationError("Requested amount must be positive")
        
        if requested_amount > invoice.outstanding_amount:
            raise ValidationError("Requested amount exceeds outstanding balance")
        
        # Calculate validity period
        valid_until = timezone.now() + timezone.timedelta(hours=valid_hours)
        
        with transaction.atomic():
            approval_request = PaymentApprovalRequest.objects.create(
                invoice=invoice,
                student=student,
                requested_amount=requested_amount,
                reason=reason,
                valid_until=valid_until,
                status='PENDING'
            )
            
            # Create audit action
            ApprovalAction.objects.create(
                approval_request=approval_request,
                actor_user=None,  # System/student request
                action='REQUESTED',
                comment=f"Requested approval for {requested_amount}"
            )
            
            return approval_request
    
    @staticmethod
    def approve_request(approval_request, principal_user, approved_amount=None, comment=None):
        """
        Approve a payment request (PRINCIPAL role only).
        """
        if not principal_user.groups.filter(name__in=['ADMIN', 'PRINCIPAL']).exists():
            raise ValidationError("Only principals can approve payment requests")
        
        if approval_request.status != 'PENDING':
            raise ValidationError(f"Cannot approve request in {approval_request.status} status")
        
        if approval_request.is_expired:
            raise ValidationError("Approval request has expired")
        
        # Default to requested amount if not specified
        if approved_amount is None:
            approved_amount = approval_request.requested_amount
        
        if approved_amount <= 0 or approved_amount > approval_request.requested_amount:
            raise ValidationError("Invalid approved amount")
        
        with transaction.atomic():
            # Update approval request
            approval_request.status = 'APPROVED'
            approval_request.approved_amount = approved_amount
            approval_request.decided_by = principal_user
            approval_request.decided_at = timezone.now()
            approval_request.decision_comment = comment
            approval_request.save(update_fields=[
                'status', 'approved_amount', 'decided_by', 
                'decided_at', 'decision_comment'
            ])
            
            # Create audit action
            ApprovalAction.objects.create(
                approval_request=approval_request,
                actor_user=principal_user,
                action='APPROVED',
                comment=comment or f"Approved {approved_amount}"
            )
            
            # Queue notification
            from notifications.services import NotificationService
            NotificationService.queue_notification(
                event_type='APPROVAL_DECISION',
                student=approval_request.student,
                approval_request=approval_request
            )
            
            return approval_request
    
    @staticmethod
    def reject_request(approval_request, principal_user, comment=None):
        """
        Reject a payment request (PRINCIPAL role only).
        """
        if not principal_user.groups.filter(name__in=['ADMIN', 'PRINCIPAL']).exists():
            raise ValidationError("Only principals can reject payment requests")
        
        if approval_request.status != 'PENDING':
            raise ValidationError(f"Cannot reject request in {approval_request.status} status")
        
        with transaction.atomic():
            # Update approval request
            approval_request.status = 'REJECTED'
            approval_request.decided_by = principal_user
            approval_request.decided_at = timezone.now()
            approval_request.decision_comment = comment
            approval_request.save(update_fields=[
                'status', 'decided_by', 'decided_at', 'decision_comment'
            ])
            
            # Create audit action
            ApprovalAction.objects.create(
                approval_request=approval_request,
                actor_user=principal_user,
                action='REJECTED',
                comment=comment or "Request rejected"
            )
            
            # Queue notification
            from notifications.services import NotificationService
            NotificationService.queue_notification(
                event_type='APPROVAL_DECISION',
                student=approval_request.student,
                approval_request=approval_request
            )
            
            return approval_request