from django import forms
from django.utils import timezone
from datetime import datetime, date
from django.core.exceptions import ValidationError


class PaymentReportForm(forms.Form):
    """Form for generating payment reports."""
    
    report_type = forms.ChoiceField(
        choices=[
            ('summary', 'Payment Summary'),
            ('detailed', 'Detailed Payment Report'),
            ('by_method', 'Payments by Method'),
            ('by_status', 'Payments by Status'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        label="Report Type"
    )
    
    date_from = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        label="From Date",
        initial=lambda: date.today().replace(day=1)  # First day of current month
    )
    
    date_to = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        label="To Date",
        initial=date.today
    )
    
    academic_year = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., 2026-2027'}),
        label="Academic Year (optional)"
    )
    
    semester = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Fall 2026'}),
        label="Semester (optional)"
    )
    
    format = forms.ChoiceField(
        choices=[
            ('html', 'HTML (View Online)'),
            ('pdf', 'PDF Download'),
            ('csv', 'CSV Export'),
            ('excel', 'Excel Export'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='html',
        label="Output Format"
    )
    
    def clean(self):
        cleaned_data = super().clean()
        date_from = cleaned_data.get('date_from')
        date_to = cleaned_data.get('date_to')
        
        if date_from and date_to and date_from > date_to:
            raise ValidationError("From date cannot be later than to date.")
        
        # Validate date range is not too large (max 1 year)
        if date_from and date_to:
            delta = date_to - date_from
            if delta.days > 366:
                raise ValidationError("Date range cannot exceed 1 year.")
        
        return cleaned_data


class InvoiceReportForm(forms.Form):
    """Form for generating invoice reports."""
    
    report_type = forms.ChoiceField(
        choices=[
            ('outstanding', 'Outstanding Invoices'),
            ('paid', 'Paid Invoices'),
            ('overdue', 'Overdue Invoices'),
            ('summary', 'Invoice Summary'),
            ('aging', 'Aging Report'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        label="Report Type"
    )
    
    date_from = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        label="From Date",
        required=False
    )
    
    date_to = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        label="To Date",
        required=False
    )
    
    academic_year = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., 2026-2027'}),
        label="Academic Year (optional)"
    )
    
    semester = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Fall 2026'}),
        label="Semester (optional)"
    )
    
    student_filter = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Student roll no or name'}),
        label="Student Filter (optional)"
    )
    
    format = forms.ChoiceField(
        choices=[
            ('html', 'HTML (View Online)'),
            ('pdf', 'PDF Download'),
            ('csv', 'CSV Export'),
            ('excel', 'Excel Export'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='html',
        label="Output Format"
    )


class StudentReportForm(forms.Form):
    """Form for generating student reports."""
    
    report_type = forms.ChoiceField(
        choices=[
            ('enrollment', 'Enrollment Report'),
            ('payment_history', 'Student Payment History'),
            ('outstanding_balances', 'Outstanding Balances'),
            ('inactive_students', 'Inactive Students'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        label="Report Type"
    )
    
    academic_year = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., 2026-2027'}),
        label="Academic Year (optional)"
    )
    
    semester = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Fall 2026'}),
        label="Semester (optional)"
    )
    
    student_status = forms.ChoiceField(
        choices=[
            ('', 'All Students'),
            ('ACTIVE', 'Active Only'),
            ('INACTIVE', 'Inactive Only'),
            ('GRADUATED', 'Graduated Only'),
        ],
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'}),
        label="Student Status Filter"
    )
    
    format = forms.ChoiceField(
        choices=[
            ('html', 'HTML (View Online)'),
            ('pdf', 'PDF Download'),
            ('csv', 'CSV Export'),
            ('excel', 'Excel Export'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='html',
        label="Output Format"
    )


class FinancialReportForm(forms.Form):
    """Form for generating financial reports."""
    
    report_type = forms.ChoiceField(
        choices=[
            ('revenue_summary', 'Revenue Summary'),
            ('monthly_collections', 'Monthly Collections'),
            ('fee_breakdown', 'Fee Type Breakdown'),
            ('discount_analysis', 'Discount Analysis'),
            ('cash_flow', 'Cash Flow Report'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        label="Report Type"
    )
    
    date_from = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        label="From Date",
        initial=lambda: date.today().replace(month=1, day=1)  # Start of current year
    )
    
    date_to = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        label="To Date",
        initial=date.today
    )
    
    group_by = forms.ChoiceField(
        choices=[
            ('month', 'Monthly'),
            ('quarter', 'Quarterly'),
            ('semester', 'By Semester'),
            ('academic_year', 'By Academic Year'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='month',
        label="Group By"
    )
    
    include_projections = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        label="Include Projections"
    )
    
    format = forms.ChoiceField(
        choices=[
            ('html', 'HTML (View Online)'),
            ('pdf', 'PDF Download'),
            ('csv', 'CSV Export'),
            ('excel', 'Excel Export'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='html',
        label="Output Format"
    )
    
    def clean(self):
        cleaned_data = super().clean()
        date_from = cleaned_data.get('date_from')
        date_to = cleaned_data.get('date_to')
        
        if date_from and date_to and date_from > date_to:
            raise ValidationError("From date cannot be later than to date.")
        
        return cleaned_data


class CustomReportForm(forms.Form):
    """Form for creating custom reports with flexible parameters."""
    
    report_name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        label="Report Name"
    )
    
    data_source = forms.ChoiceField(
        choices=[
            ('students', 'Students'),
            ('invoices', 'Invoices'),
            ('payments', 'Payments'),
            ('enrollments', 'Enrollments'),
            ('courses', 'Courses'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        label="Primary Data Source"
    )
    
    filters = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        required=False,
        help_text="JSON format filters (optional)",
        label="Custom Filters"
    )
    
    columns = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        help_text="Comma-separated list of columns to include",
        label="Columns to Include"
    )
    
    sort_by = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        label="Sort By Column"
    )
    
    limit = forms.IntegerField(
        min_value=1,
        max_value=10000,
        required=False,
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
        label="Limit Results (optional)"
    )
    
    format = forms.ChoiceField(
        choices=[
            ('html', 'HTML (View Online)'),
            ('pdf', 'PDF Download'),
            ('csv', 'CSV Export'),
            ('excel', 'Excel Export'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='html',
        label="Output Format"
    )
    
    def clean_filters(self):
        filters = self.cleaned_data.get('filters')
        if filters:
            try:
                import json
                json.loads(filters)
            except json.JSONDecodeError:
                raise ValidationError("Filters must be in valid JSON format")
        return filters


class ReportScheduleForm(forms.Form):
    """Form for scheduling automatic reports."""
    
    report_name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        label="Schedule Name"
    )
    
    report_type = forms.ChoiceField(
        choices=[
            ('payment', 'Payment Report'),
            ('invoice', 'Invoice Report'),
            ('financial', 'Financial Report'),
            ('student', 'Student Report'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        label="Report Type"
    )
    
    frequency = forms.ChoiceField(
        choices=[
            ('daily', 'Daily'),
            ('weekly', 'Weekly'),
            ('monthly', 'Monthly'),
            ('quarterly', 'Quarterly'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        label="Frequency"
    )
    
    recipients = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        help_text="Comma-separated email addresses",
        label="Email Recipients"
    )
    
    format = forms.ChoiceField(
        choices=[
            ('pdf', 'PDF'),
            ('excel', 'Excel'),
            ('csv', 'CSV'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='pdf',
        label="Output Format"
    )
    
    is_active = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        label="Active"
    )
    
    def clean_recipients(self):
        recipients = self.cleaned_data.get('recipients', '')
        emails = [email.strip() for email in recipients.split(',') if email.strip()]
        
        # Basic email validation
        import re
        email_pattern = re.compile(r'^[^@]+@[^@]+\.[^@]+$')
        
        for email in emails:
            if not email_pattern.match(email):
                raise ValidationError(f"Invalid email address: {email}")
        
        return recipients