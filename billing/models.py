import uuid
from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from django.core.exceptions import ValidationError

from students.models import Student


class FeeItem(models.Model):
    """Master fee items that can be charged."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    item_code = models.CharField(
        max_length=50, unique=True, help_text="Unique fee item code"
    )
    name = models.CharField(max_length=200)
    category = models.CharField(
        max_length=50,
        choices=[
            ("TUITION", "Tuition Fee"),
            ("LIBRARY", "Library Fee"),
            ("LABORATORY", "Laboratory Fee"),
            ("SPORTS", "Sports Fee"),
            ("EXAMINATION", "Examination Fee"),
            ("ACCOMMODATION", "Accommodation"),
            ("TRANSPORT", "Transport"),
            ("OTHER", "Other"),
        ],
        default="OTHER",
    )
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return f"{self.item_code} - {self.name}"


class Invoice(models.Model):
    """Student invoice for fees."""

    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("ISSUED", "Issued"),
        ("PARTIALLY_PAID", "Partially Paid"),
        ("PAID", "Paid"),
        ("CANCELLED", "Cancelled"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice_no = models.CharField(max_length=50, unique=True)
    students = models.ForeignKey(
        "students.Student",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="invoices",
    )
    enrollment = models.ForeignKey(
        "academics.Enrollment", on_delete=models.CASCADE, related_name="invoices"
    )

    invoice_date = models.DateField()
    due_date = models.DateField()

    total_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    paid_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    outstanding_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )

    min_pay_without_approval = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("1000.00"),
        help_text="Minimum payment amount that requires approval (snapshot)",
    )

    currency = models.CharField(max_length=3, default="USD")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="DRAFT")

    description = models.TextField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    issued_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["invoice_no"]),
            models.Index(fields=["status"]),
            models.Index(fields=["due_date"]),
            models.Index(fields=["enrollment"]),
        ]

    def __str__(self):
        return f"Invoice {self.invoice_no} - {self.enrollment.student.roll_no}"

    def get_absolute_url(self):
        return reverse("billing:invoice_detail", kwargs={"pk": self.pk})

    @property
    def is_overdue(self):
        return self.due_date < timezone.now().date() and self.status in [
            "ISSUED",
            "PARTIALLY_PAID",
        ]

    @property
    def student(self):
        return self.enrollment.student

    def can_be_cancelled(self):
        return not self.payments.filter(status="APPROVED").exists()


class InvoiceLine(models.Model):
    """Line items in an invoice (fees, penalties, discounts)."""

    LINE_TYPE_CHOICES = [
        ("FEE", "Fee"),
        ("PENALTY", "Penalty"),
        ("DISCOUNT", "Discount"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    fee_item = models.ForeignKey(
        FeeItem, on_delete=models.SET_NULL, null=True, blank=True
    )

    description = models.CharField(max_length=500)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    line_type = models.CharField(max_length=10, choices=LINE_TYPE_CHOICES)

    is_manual = models.BooleanField(
        default=False, help_text="Manually added line (penalty/adjustment)"
    )
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.invoice.invoice_no} - {self.description}"

    @property
    def line_total(self):
        return self.amount * self.quantity

    def clean(self):
        if self.line_type == "DISCOUNT" and self.amount > 0:
            raise ValidationError("Discount amounts must be negative")
        if self.line_type in ["FEE", "PENALTY"] and self.amount <= 0:
            raise ValidationError("Fee and penalty amounts must be positive")


class PaymentApprovalRequest(models.Model):
    """Payment approval requests for amounts below threshold."""

    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
        ("EXPIRED", "Expired"),
        ("CANCELLED", "Cancelled"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE, related_name="approval_requests"
    )
    student = models.ForeignKey(
        "students.Student", on_delete=models.CASCADE, related_name="approval_requests"
    )

    requested_amount = models.DecimalField(max_digits=10, decimal_places=2)
    approved_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    used_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )

    reason = models.TextField(help_text="Reason for requesting approval")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")

    valid_until = models.DateTimeField(help_text="Approval expiry date/time")

    decided_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approval_decisions",
        help_text="Principal who made the decision",
    )
    decision_comment = models.TextField(blank=True, null=True)

    requested_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-requested_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["valid_until"]),
            models.Index(fields=["invoice"]),
        ]

    def __str__(self):
        return f"Approval {self.id} - {self.student.roll_no} - {self.requested_amount}"

    @property
    def remaining_amount(self):
        return self.approved_amount - self.used_amount

    @property
    def is_expired(self):
        return self.valid_until < timezone.now()

    def can_be_used_for_payment(self, amount):
        return (
            self.status == "APPROVED"
            and not self.is_expired
            and self.remaining_amount >= amount
        )


class ApprovalAction(models.Model):
    """Audit trail for approval request actions."""

    ACTION_CHOICES = [
        ("REQUESTED", "Requested"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
        ("COMMENTED", "Commented"),
        ("CANCELLED", "Cancelled"),
        ("EXPIRED", "Expired"),
        ("USED", "Used"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    approval_request = models.ForeignKey(
        PaymentApprovalRequest, on_delete=models.CASCADE, related_name="actions"
    )
    actor_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    comment = models.TextField(blank=True, null=True)
    acted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-acted_at"]

    def __str__(self):
        return f"{self.action} by {self.actor_user} at {self.acted_at}"


class Payment(models.Model):
    """Payment records against invoices."""

    MODE_CHOICES = [
        ("CASH", "Cash"),
        ("CARD", "Credit/Debit Card"),
        ("UPI", "UPI"),
        ("BANK_TRANSFER", "Bank Transfer"),
        ("CHEQUE", "Cheque"),
        ("ONLINE", "Online Payment"),
    ]

    STATUS_CHOICES = [
        ("APPROVED", "Approved"),
        ("CANCELLED", "Cancelled"),
        ("REVERSED", "Reversed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE, related_name="payments"
    )
    approval_request = models.ForeignKey(
        PaymentApprovalRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="Required if payment amount < invoice.min_pay_without_approval",
    )

    receipt_no = models.CharField(max_length=100, unique=True)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    mode = models.CharField(max_length=20, choices=MODE_CHOICES)
    reference_no = models.CharField(
        max_length=200, blank=True, null=True, help_text="Transaction/cheque reference"
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="APPROVED")
    collected_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="collected_payments",
        help_text="Cashier who collected the payment",
    )

    paid_at = models.DateTimeField(help_text="Date/time when payment was made")
    created_at = models.DateTimeField(auto_now_add=True)

    notes = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ["-paid_at"]
        indexes = [
            models.Index(fields=["receipt_no"]),
            models.Index(fields=["invoice"]),
            models.Index(fields=["status"]),
            models.Index(fields=["paid_at"]),
        ]

    def __str__(self):
        return f"Payment {self.receipt_no} - {self.amount_paid}"

    def get_absolute_url(self):
        return reverse("billing:payment_detail", kwargs={"pk": self.pk})

    @property
    def student(self):
        return self.invoice.student

    def clean(self):
        if (
            self.amount_paid < self.invoice.min_pay_without_approval
            and not self.approval_request
        ):
            raise ValidationError(
                f"Payment of {self.amount_paid} requires approval "
                f"(threshold: {self.invoice.min_pay_without_approval})"
            )
        if self.approval_request and not self.approval_request.can_be_used_for_payment(
            self.amount_paid
        ):
            raise ValidationError(
                "Invalid or insufficient approval for this payment amount"
            )


class Discount(models.Model):
    """Master discount definitions."""

    DISCOUNT_TYPE_CHOICES = [
        ("PERCENT", "Percentage"),
        ("FIXED", "Fixed Amount"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)

    discount_type = models.CharField(max_length=10, choices=DISCOUNT_TYPE_CHOICES)
    value = models.DecimalField(
        max_digits=10, decimal_places=2, help_text="Percentage (0-100) or fixed amount"
    )

    requires_approval = models.BooleanField(default=False)
    valid_from = models.DateField()
    valid_until = models.DateField(blank=True, null=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.get_discount_type_display()})"

    def calculate_discount_amount(self, base_amount):
        if self.discount_type == "PERCENT":
            return base_amount * (self.value / Decimal("100"))
        return min(self.value, base_amount)

    @property
    def is_valid(self):
        today = timezone.now().date()
        return (
            self.is_active
            and self.valid_from <= today
            and (not self.valid_until or self.valid_until >= today)
        )


class InvoiceDiscount(models.Model):
    """Applied discounts on invoices."""

    STATUS_CHOICES = [
        ("PENDING", "Pending Approval"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE, related_name="applied_discounts"
    )
    discount = models.ForeignKey(
        Discount, on_delete=models.CASCADE, related_name="applications"
    )
    applied_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="APPROVED")
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_discounts",
    )
    applied_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-applied_at"]
        unique_together = ["invoice", "discount"]

    def __str__(self):
        return (
            f"{self.discount.name} on {self.invoice.invoice_no} - {self.applied_amount}"
        )

    def save(self, *args, **kwargs):
        if not self.discount.requires_approval and self.status == "APPROVED":
            self.approved_at = timezone.now()

        super().save(*args, **kwargs)

        if self.status == "APPROVED" and not hasattr(self, "_invoice_line_created"):
            from django.db import transaction

            with transaction.atomic():
                existing_line = self.invoice.lines.filter(
                    line_type="DISCOUNT", description__contains=self.discount.name
                ).first()

                if not existing_line:
                    InvoiceLine.objects.create(
                        invoice=self.invoice,
                        description=f"Discount: {self.discount.name}",
                        amount=-self.applied_amount,
                        line_type="DISCOUNT",
                        is_manual=True,
                        created_by=self.approved_by,
                    )
                    self._invoice_line_created = True
