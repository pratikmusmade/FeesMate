import json

from django import forms
from django.core.exceptions import ValidationError

from academics.models import Enrollment
from billing.models import Invoice, Payment
from students.models import Student
from .models import NotificationTemplate, NotificationLog


class NotificationTemplateForm(forms.ModelForm):
    class Meta:
        model = NotificationTemplate
        fields = [
            "event_type",
            "channel",
            "template_code",
            "name",
            "subject_template",
            "body_template",
            "is_active",
            "send_immediately",
        ]
        widgets = {
            "event_type": forms.Select(attrs={"class": "form-control"}),
            "channel": forms.Select(attrs={"class": "form-control"}),
            "template_code": forms.TextInput(attrs={"class": "form-control"}),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "subject_template": forms.TextInput(attrs={"class": "form-control"}),
            "body_template": forms.Textarea(attrs={"class": "form-control", "rows": 8}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "send_immediately": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
        help_texts = {
            "template_code": "Unique code such as invoice_issued or general_notice.",
            "subject_template": "Use placeholders like {student_name}, {invoice_number}, {total_amount}.",
            "body_template": "Use placeholders like {student_name}, {course_name}, {due_date}.",
        }

    def clean_template_code(self):
        code = (self.cleaned_data.get("template_code") or "").strip().lower().replace(" ", "_")
        queryset = NotificationTemplate.objects.filter(template_code__iexact=code)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise ValidationError("A template with this code already exists.")
        return code

    def clean_subject_template(self):
        subject = self.cleaned_data.get("subject_template")
        if subject and len(subject) > 500:
            raise ValidationError("Subject template is too long.")
        return subject


class NotificationLogSearchForm(forms.Form):
    search_query = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Search by student, email, subject..."}
        ),
    )
    channel = forms.ChoiceField(
        choices=[("", "All")] + list(NotificationTemplate.CHANNEL_CHOICES),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    status = forms.ChoiceField(
        choices=[("", "All")] + list(NotificationLog.STATUS_CHOICES),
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


class SendNotificationForm(forms.Form):
    student = forms.ModelChoiceField(
        queryset=Student.objects.all().order_by("roll_no"),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    template = forms.ModelChoiceField(
        queryset=NotificationTemplate.objects.filter(is_active=True).order_by("name"),
        required=False,
        empty_label="No template (use custom subject/message)",
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    subject = forms.CharField(
        max_length=500,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    message = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 6}),
    )
    context_data = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        help_text='Optional JSON for extra placeholders, for example {"custom_note": "Bring documents"}.',
    )

    def clean_context_data(self):
        context_data = self.cleaned_data.get("context_data")
        if context_data:
            try:
                json.loads(context_data)
            except json.JSONDecodeError:
                raise ValidationError("Context data must be valid JSON.")
        return context_data

    def clean(self):
        cleaned_data = super().clean()
        template = cleaned_data.get("template")
        subject = cleaned_data.get("subject")
        message = cleaned_data.get("message")

        if not template and (not subject or not message):
            raise ValidationError("Provide a template or enter both subject and message.")
        return cleaned_data


class BulkNotificationForm(forms.Form):
    template = forms.ModelChoiceField(
        queryset=NotificationTemplate.objects.filter(is_active=True).order_by("name"),
        required=False,
        empty_label="No template (use custom subject/message)",
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    recipient_group = forms.ChoiceField(
        choices=[
            ("active_students", "All Active Students"),
            ("enrolled_current_semester", "Students Enrolled This Semester"),
            ("outstanding_invoices", "Students with Outstanding Invoices"),
            ("overdue_payments", "Students with Overdue Invoices"),
        ],
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    academic_year = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    semester = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    subject = forms.CharField(
        max_length=500,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    message = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 6}),
    )
    test_mode = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    def clean(self):
        cleaned_data = super().clean()
        template = cleaned_data.get("template")
        subject = cleaned_data.get("subject")
        message = cleaned_data.get("message")
        if not template and (not subject or not message):
            raise ValidationError("Provide a template or enter both subject and message.")
        return cleaned_data


class SendInvoiceNotificationForm(forms.Form):
    invoice = forms.ModelChoiceField(
        queryset=Invoice.objects.select_related("enrollment__student", "enrollment__course").all().order_by("-created_at"),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    template = forms.ModelChoiceField(
        queryset=NotificationTemplate.objects.filter(is_active=True, event_type="INVOICE_ISSUED").order_by("name"),
        required=False,
        empty_label="Use default INVOICE_ISSUED template",
        widget=forms.Select(attrs={"class": "form-control"}),
    )


class SendPaymentNotificationForm(forms.Form):
    payment = forms.ModelChoiceField(
        queryset=Payment.objects.select_related("invoice__enrollment__student", "invoice__enrollment__course").all().order_by("-created_at"),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    template = forms.ModelChoiceField(
        queryset=NotificationTemplate.objects.filter(is_active=True, event_type="PAYMENT_RECEIVED").order_by("name"),
        required=False,
        empty_label="Use default PAYMENT_RECEIVED template",
        widget=forms.Select(attrs={"class": "form-control"}),
    )
