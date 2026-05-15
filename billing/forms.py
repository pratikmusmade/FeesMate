from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import (
    Invoice,
    Payment,
    PaymentApprovalRequest,
    FeeItem,
    Discount,
    InvoiceLine,
)


class InvoiceForm(forms.ModelForm):
    line_description = forms.CharField(
        max_length=500,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control"}),
        help_text="Main fee description for this invoice.",
    )
    line_amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=True,
        widget=forms.NumberInput(
            attrs={"class": "form-control", "step": "0.01", "min": "0.01"}
        ),
        help_text="Main fee amount for this invoice.",
    )

    class Meta:
        model = Invoice
        fields = [
            "invoice_no",
            "students",
            "enrollment",
            "invoice_date",
            "due_date",
            "min_pay_without_approval",
            "currency",
            "status",
            "description",
            "notes",
        ]
        widgets = {
            "invoice_no": forms.TextInput(attrs={"class": "form-control"}),
            "enrollment": forms.Select(attrs={"class": "form-control"}),
            "invoice_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "due_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "min_pay_without_approval": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
            "currency": forms.TextInput(attrs={"class": "form-control"}),
            "status": forms.Select(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["enrollment"].queryset = (
            self.fields["enrollment"].queryset.select_related("student", "course").order_by("student__roll_no")
        )

        if self.instance and self.instance.pk:
            first_fee_line = self.instance.lines.filter(line_type="FEE").order_by("created_at").first()
            if first_fee_line:
                self.fields["line_description"].initial = first_fee_line.description
                self.fields["line_amount"].initial = first_fee_line.amount

    def clean_due_date(self):
        due_date = self.cleaned_data.get("due_date")
        invoice_date = self.cleaned_data.get("invoice_date") or timezone.now().date()
        if due_date and due_date < invoice_date:
            raise ValidationError("Due date cannot be earlier than invoice date.")
        return due_date

    def clean_currency(self):
        currency = self.cleaned_data.get("currency")
        return currency.upper().strip() if currency else currency


class InvoiceSearchForm(forms.Form):
    search_query = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Search by invoice no, student, or course..."}
        ),
    )
    status = forms.ChoiceField(
        choices=[("", "All")] + list(Invoice.STATUS_CHOICES),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    academic_year = forms.CharField(
        max_length=30,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Academic year..."}),
    )
    semester = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Semester..."}),
    )


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = [
            "invoice",
            "approval_request",
            "receipt_no",
            "amount_paid",
            "mode",
            "reference_no",
            "paid_at",
            "notes",
        ]
        widgets = {
            "invoice": forms.Select(attrs={"class": "form-control"}),
            "approval_request": forms.Select(attrs={"class": "form-control"}),
            "receipt_no": forms.TextInput(attrs={"class": "form-control"}),
            "amount_paid": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0.01"}),
            "mode": forms.Select(attrs={"class": "form-control"}),
            "reference_no": forms.TextInput(attrs={"class": "form-control"}),
            "paid_at": forms.DateTimeInput(attrs={"class": "form-control", "type": "datetime-local"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["invoice"].queryset = (
            self.fields["invoice"].queryset.select_related("enrollment__student", "enrollment__course").order_by("-created_at")
        )
        self.fields["approval_request"].queryset = (
            PaymentApprovalRequest.objects.select_related("student", "invoice").filter(status="APPROVED").order_by("-requested_at")
        )
        self.fields["approval_request"].required = False
        self.fields["approval_request"].empty_label = "No approval request"

        if not self.instance.pk:
            self.fields["paid_at"].initial = timezone.localtime().strftime("%Y-%m-%dT%H:%M")

    def clean_paid_at(self):
        paid_at = self.cleaned_data.get("paid_at")
        if paid_at and paid_at > timezone.now():
            raise ValidationError("Payment date/time cannot be in the future.")
        return paid_at

    def clean(self):
        cleaned_data = super().clean()
        invoice = cleaned_data.get("invoice")
        amount_paid = cleaned_data.get("amount_paid")
        approval_request = cleaned_data.get("approval_request")

        if invoice and amount_paid:
            effective_outstanding = invoice.outstanding_amount or Decimal("0.00")

            if self.instance and self.instance.pk:
                existing_amount = self.instance.amount_paid or Decimal("0.00")
                effective_outstanding += existing_amount

            if amount_paid > effective_outstanding:
                raise ValidationError(
                    f"Payment amount ({amount_paid}) exceeds outstanding balance ({effective_outstanding})."
                )

            min_pay = invoice.min_pay_without_approval or Decimal("0.00")

            if amount_paid < min_pay and not approval_request:
                raise ValidationError(
                    f"Payments below {min_pay} require an approved approval request."
                )

            if approval_request:
                if approval_request.invoice_id != invoice.id:
                    raise ValidationError("Selected approval request does not belong to this invoice.")
                if not approval_request.can_be_used_for_payment(amount_paid):
                    raise ValidationError(
                        "Selected approval request is expired or does not have enough remaining amount."
                    )

        return cleaned_data

class PaymentSearchForm(forms.Form):
    search_query = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Search by receipt, invoice, student..."}
        ),
    )
    status = forms.ChoiceField(
        choices=[("", "All")] + list(Payment.STATUS_CHOICES),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    mode = forms.ChoiceField(
        choices=[("", "All")] + list(Payment.MODE_CHOICES),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )

    def clean(self):
        cleaned_data = super().clean()
        date_from = cleaned_data.get("date_from")
        date_to = cleaned_data.get("date_to")
        if date_from and date_to and date_from > date_to:
            raise ValidationError("From date cannot be after To date.")
        return cleaned_data


class FeeItemForm(forms.ModelForm):
    class Meta:
        model = FeeItem
        fields = ["item_code", "name", "category", "description", "is_active"]
        widgets = {
            "item_code": forms.TextInput(attrs={"class": "form-control"}),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "category": forms.Select(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean_item_code(self):
        item_code = self.cleaned_data.get("item_code")
        return item_code.upper().strip() if item_code else item_code


class DiscountForm(forms.ModelForm):
    class Meta:
        model = Discount
        fields = [
            "name",
            "description",
            "discount_type",
            "value",
            "requires_approval",
            "valid_from",
            "valid_until",
            "is_active",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "discount_type": forms.Select(attrs={"class": "form-control"}),
            "value": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
            "requires_approval": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "valid_from": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "valid_until": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        discount_type = cleaned_data.get("discount_type")
        value = cleaned_data.get("value")
        valid_from = cleaned_data.get("valid_from")
        valid_until = cleaned_data.get("valid_until")

        if value is not None:
            if value <= 0:
                raise ValidationError("Discount value must be greater than zero.")
            if discount_type == "PERCENT" and value > 100:
                raise ValidationError("Percentage discount cannot exceed 100.")

        if valid_from and valid_until and valid_until < valid_from:
            raise ValidationError("Valid until date cannot be earlier than valid from date.")

        return cleaned_data


class PenaltyForm(forms.Form):
    invoice = forms.ModelChoiceField(
        queryset=Invoice.objects.select_related("enrollment__student", "enrollment__course").all(),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    reason = forms.CharField(
        max_length=500,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
    )
    amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0.01"}),
    )


class PenaltyEditForm(forms.ModelForm):
    class Meta:
        model = InvoiceLine
        fields = ["description", "amount", "quantity"]
        widgets = {
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "amount": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0.01"}),
            "quantity": forms.NumberInput(attrs={"class": "form-control", "min": "1"}),
        }

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount <= 0:
            raise ValidationError("Penalty amount must be positive.")
        return amount


class ApprovalRequestForm(forms.Form):
    invoice = forms.ModelChoiceField(
        queryset=Invoice.objects.select_related("enrollment__student", "enrollment__course").filter(status__in=["ISSUED", "PARTIALLY_PAID"]),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    requested_amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0.01"}),
    )
    reason = forms.CharField(widget=forms.Textarea(attrs={"class": "form-control", "rows": 4}))
    valid_hours = forms.IntegerField(
        min_value=1,
        initial=72,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": "1"}),
        help_text="How many hours the approval should remain valid.",
    )

    def clean(self):
        cleaned_data = super().clean()
        invoice = cleaned_data.get("invoice")
        requested_amount = cleaned_data.get("requested_amount")
        if invoice and requested_amount and requested_amount > invoice.outstanding_amount:
            raise ValidationError("Requested amount cannot exceed outstanding balance.")
        return cleaned_data


class ApprovalDecisionForm(forms.Form):
    approved_amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0.01"}),
    )
    comment = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 4}),
    )


class DiscountApplyForm(forms.Form):
    invoice = forms.ModelChoiceField(
        queryset=Invoice.objects.select_related("enrollment__student", "enrollment__course").filter(status__in=["DRAFT", "ISSUED", "PARTIALLY_PAID"]),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    discount = forms.ModelChoiceField(
        queryset=Discount.objects.all().order_by("name"),
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    def clean(self):
        cleaned_data = super().clean()
        invoice = cleaned_data.get("invoice")
        discount = cleaned_data.get("discount")
        if invoice and discount and invoice.applied_discounts.filter(discount=discount).exists():
            raise ValidationError("This discount is already applied to the selected invoice.")
        return cleaned_data
