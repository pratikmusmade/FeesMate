from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from .models import (
    FeeItem, Invoice, InvoiceLine, Payment, PaymentApprovalRequest, 
    ApprovalAction, Discount, InvoiceDiscount
)


class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    extra = 0
    readonly_fields = ['id', 'created_at', 'line_total']
    fields = ['fee_item', 'description', 'amount', 'quantity', 'line_type', 'is_manual', 'created_by', 'line_total']
    
    def line_total(self, obj):
        if obj.pk:
            return f"{obj.amount * obj.quantity:.2f}"
        return "-"
    line_total.short_description = "Line Total"


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ['id', 'created_at', 'receipt_no']
    fields = ['receipt_no', 'amount_paid', 'mode', 'status', 'collected_by', 'paid_at']
    
    def get_readonly_fields(self, request, obj=None):
        # Make payments readonly if already approved (posted)
        readonly = list(self.readonly_fields)
        if obj and obj.pk:
            # If invoice has approved payments, make payment fields readonly
            if obj.payments.filter(status='APPROVED').exists():
                readonly.extend(['amount_paid', 'mode', 'collected_by', 'paid_at'])
        return readonly


class ApprovalActionInline(admin.TabularInline):
    model = ApprovalAction
    extra = 0
    readonly_fields = ['id', 'acted_at']
    fields = ['actor_user', 'action', 'comment', 'acted_at']


@admin.register(FeeItem)
class FeeItemAdmin(admin.ModelAdmin):
    list_display = ['item_code', 'name', 'category', 'is_active', 'created_at']
    list_filter = ['category', 'is_active', 'created_at']
    search_fields = ['item_code', 'name', 'description']
    ordering = ['category', 'name']
    readonly_fields = ['id', 'created_at']


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ['invoice_no', 'student_info', 'course_info', 'status_badge', 'total_amount', 'paid_amount', 'outstanding_amount', 'due_date', 'is_overdue_badge']
    list_filter = ['status', 'currency', 'due_date', 'invoice_date', 'created_at']
    search_fields = ['invoice_no', 'enrollment__student__roll_no', 'enrollment__student__full_name', 'enrollment__course__course_code']
    ordering = ['-created_at']
    readonly_fields = ['id', 'total_amount', 'paid_amount', 'outstanding_amount', 'created_at', 'updated_at', 'issued_at']
    inlines = [InvoiceLineInline, PaymentInline]
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Invoice Information', {
            'fields': ('invoice_no', 'enrollment', 'status', 'description')
        }),
        ('Dates', {
            'fields': ('invoice_date', 'due_date', 'issued_at')
        }),
        ('Financial Details', {
            'fields': ('total_amount', 'paid_amount', 'outstanding_amount', 'min_pay_without_approval', 'currency')
        }),
        ('Notes', {
            'fields': ('notes',)
        }),
        ('System Information', {
            'fields': ('id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def student_info(self, obj):
        if obj.enrollment and obj.enrollment.student:
            return f"{obj.enrollment.student.roll_no} - {obj.enrollment.student.full_name}"
        return "-"
    student_info.short_description = "Student"
    student_info.admin_order_field = 'enrollment__student__roll_no'
    
    def course_info(self, obj):
        if obj.enrollment and obj.enrollment.course:
            return f"{obj.enrollment.course.course_code}"
        return "-"
    course_info.short_description = "Course"
    course_info.admin_order_field = 'enrollment__course__course_code'
    
    def status_badge(self, obj):
        colors = {
            'DRAFT': 'secondary',
            'ISSUED': 'primary', 
            'PARTIALLY_PAID': 'warning',
            'PAID': 'success',
            'CANCELLED': 'danger'
        }
        color = colors.get(obj.status, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = "Status"
    status_badge.admin_order_field = 'status'
    
    def is_overdue_badge(self, obj):
        if obj.is_overdue:
            return format_html('<span class="badge bg-danger">OVERDUE</span>')
        return format_html('<span class="badge bg-success">OK</span>')
    is_overdue_badge.short_description = "Due Status"
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'enrollment__student', 'enrollment__course'
        )


@admin.register(InvoiceLine)
class InvoiceLineAdmin(admin.ModelAdmin):
    list_display = ['invoice', 'description', 'line_type_badge', 'amount', 'quantity', 'line_total', 'is_manual', 'created_by', 'created_at']
    list_filter = ['line_type', 'is_manual', 'created_at']
    search_fields = ['invoice__invoice_no', 'description', 'fee_item__name']
    ordering = ['-created_at']
    readonly_fields = ['id', 'line_total', 'created_at']
    
    def line_type_badge(self, obj):
        colors = {
            'FEE': 'primary',
            'PENALTY': 'warning', 
            'DISCOUNT': 'success'
        }
        color = colors.get(obj.line_type, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color, obj.get_line_type_display()
        )
    line_type_badge.short_description = "Type"
    line_type_badge.admin_order_field = 'line_type'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('invoice', 'fee_item', 'created_by')


@admin.register(PaymentApprovalRequest)
class PaymentApprovalRequestAdmin(admin.ModelAdmin):
    list_display = ['id', 'student_info', 'invoice_no', 'status_badge', 'requested_amount', 'approved_amount', 'used_amount', 'remaining_amount', 'valid_until', 'is_expired_badge', 'requested_at']
    list_filter = ['status', 'valid_until', 'requested_at', 'decided_at']
    search_fields = ['student__roll_no', 'student__full_name', 'invoice__invoice_no', 'reason']
    ordering = ['-requested_at']
    readonly_fields = ['id', 'remaining_amount', 'is_expired', 'requested_at', 'decided_at']
    inlines = [ApprovalActionInline]
    date_hierarchy = 'requested_at'
    
    fieldsets = (
        ('Request Information', {
            'fields': ('invoice', 'student', 'status')
        }),
        ('Amounts', {
            'fields': ('requested_amount', 'approved_amount', 'used_amount', 'remaining_amount')
        }),
        ('Details', {
            'fields': ('reason', 'decision_comment')
        }),
        ('Validity & Decision', {
            'fields': ('valid_until', 'is_expired', 'decided_by', 'decided_at')
        }),
        ('System Information', {
            'fields': ('id', 'requested_at'),
            'classes': ('collapse',)
        }),
    )
    
    def student_info(self, obj):
        return f"{obj.student.roll_no} - {obj.student.full_name}"
    student_info.short_description = "Student"
    student_info.admin_order_field = 'student__roll_no'
    
    def invoice_no(self, obj):
        return obj.invoice.invoice_no
    invoice_no.short_description = "Invoice"
    invoice_no.admin_order_field = 'invoice__invoice_no'
    
    def status_badge(self, obj):
        colors = {
            'PENDING': 'warning',
            'APPROVED': 'success',
            'REJECTED': 'danger',
            'EXPIRED': 'secondary',
            'CANCELLED': 'dark'
        }
        color = colors.get(obj.status, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = "Status"
    status_badge.admin_order_field = 'status'
    
    def is_expired_badge(self, obj):
        if obj.is_expired:
            return format_html('<span class="badge bg-danger">EXPIRED</span>')
        return format_html('<span class="badge bg-success">VALID</span>')
    is_expired_badge.short_description = "Validity"
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('student', 'invoice', 'decided_by')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['receipt_no', 'invoice_no', 'student_info', 'amount_paid', 'mode', 'status_badge', 'collected_by', 'paid_at', 'created_at']
    list_filter = ['mode', 'status', 'paid_at', 'created_at']
    search_fields = ['receipt_no', 'invoice__invoice_no', 'invoice__enrollment__student__roll_no', 'reference_no']
    ordering = ['-paid_at']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'paid_at'
    
    fieldsets = (
        ('Payment Information', {
            'fields': ('receipt_no', 'invoice', 'approval_request', 'status')
        }),
        ('Payment Details', {
            'fields': ('amount_paid', 'mode', 'reference_no', 'paid_at')
        }),
        ('Processing Information', {
            'fields': ('collected_by', 'notes')
        }),
        ('System Information', {
            'fields': ('id', 'created_at'),
            'classes': ('collapse',)
        }),
    )
    
    def invoice_no(self, obj):
        return obj.invoice.invoice_no
    invoice_no.short_description = "Invoice"
    invoice_no.admin_order_field = 'invoice__invoice_no'
    
    def student_info(self, obj):
        if obj.invoice and obj.invoice.enrollment and obj.invoice.enrollment.student:
            return f"{obj.invoice.enrollment.student.roll_no}"
        return "-"
    student_info.short_description = "Student"
    
    def status_badge(self, obj):
        colors = {
            'APPROVED': 'success',
            'CANCELLED': 'warning',
            'REVERSED': 'danger'
        }
        color = colors.get(obj.status, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = "Status"
    status_badge.admin_order_field = 'status'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'invoice__enrollment__student', 'invoice', 'collected_by', 'approval_request'
        )


@admin.register(ApprovalAction)
class ApprovalActionAdmin(admin.ModelAdmin):
    list_display = ['approval_request', 'actor_user', 'action_badge', 'comment', 'acted_at']
    list_filter = ['action', 'acted_at']
    search_fields = ['approval_request__student__roll_no', 'actor_user__username', 'comment']
    ordering = ['-acted_at']
    readonly_fields = ['id', 'acted_at']
    
    def action_badge(self, obj):
        colors = {
            'REQUESTED': 'info',
            'APPROVED': 'success',
            'REJECTED': 'danger',
            'COMMENTED': 'warning',
            'CANCELLED': 'secondary',
            'EXPIRED': 'dark'
        }
        color = colors.get(obj.action, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color, obj.get_action_display()
        )
    action_badge.short_description = "Action"
    action_badge.admin_order_field = 'action'


@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    list_display = ['name', 'discount_type_badge', 'value', 'requires_approval', 'valid_from', 'valid_until', 'is_active_badge', 'created_at']
    list_filter = ['discount_type', 'requires_approval', 'is_active', 'valid_from', 'valid_until', 'created_at']
    search_fields = ['name', 'description']
    ordering = ['name']
    readonly_fields = ['id', 'is_valid', 'created_at']
    
    fieldsets = (
        ('Discount Information', {
            'fields': ('name', 'description')
        }),
        ('Discount Configuration', {
            'fields': ('discount_type', 'value', 'requires_approval')
        }),
        ('Validity Period', {
            'fields': ('valid_from', 'valid_until', 'is_active', 'is_valid')
        }),
        ('System Information', {
            'fields': ('id', 'created_at'),
            'classes': ('collapse',)
        }),
    )
    
    def discount_type_badge(self, obj):
        colors = {
            'PERCENT': 'info',
            'FIXED': 'primary'
        }
        color = colors.get(obj.discount_type, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color, obj.get_discount_type_display()
        )
    discount_type_badge.short_description = "Type"
    discount_type_badge.admin_order_field = 'discount_type'
    
    def is_active_badge(self, obj):
        if obj.is_active:
            return format_html('<span class="badge bg-success">ACTIVE</span>')
        return format_html('<span class="badge bg-secondary">INACTIVE</span>')
    is_active_badge.short_description = "Status"


@admin.register(InvoiceDiscount)
class InvoiceDiscountAdmin(admin.ModelAdmin):
    list_display = ['invoice_no', 'discount_name', 'applied_amount', 'status_badge', 'approved_by', 'applied_at']
    list_filter = ['status', 'applied_at', 'approved_at']
    search_fields = ['invoice__invoice_no', 'discount__name']
    ordering = ['-applied_at']
    readonly_fields = ['id', 'applied_at', 'approved_at']
    
    def invoice_no(self, obj):
        return obj.invoice.invoice_no
    invoice_no.short_description = "Invoice"
    invoice_no.admin_order_field = 'invoice__invoice_no'
    
    def discount_name(self, obj):
        return obj.discount.name
    discount_name.short_description = "Discount"
    discount_name.admin_order_field = 'discount__name'
    
    def status_badge(self, obj):
        colors = {
            'PENDING': 'warning',
            'APPROVED': 'success',
            'REJECTED': 'danger'
        }
        color = colors.get(obj.status, 'secondary')
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = "Status"
    status_badge.admin_order_field = 'status'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('invoice', 'discount', 'approved_by')
