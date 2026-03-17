import csv
from collections import defaultdict
from decimal import Decimal

from home.mixins import ReportsAccessMixin
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponse
from django.utils import timezone
from django.views.generic import TemplateView, View

from academics.models import Enrollment
from billing.models import Discount, Invoice, InvoiceDiscount, InvoiceLine, Payment
from students.models import Student


def to_decimal(value):
    return value if value is not None else Decimal("0.00")


def apply_common_invoice_filters(queryset, request):
    academic_year = request.GET.get("academic_year", "").strip()
    semester = request.GET.get("semester", "").strip()
    search = request.GET.get("search", "").strip()
    status = request.GET.get("status", "").strip()

    if academic_year:
        queryset = queryset.filter(enrollment__course__academic_year__icontains=academic_year)
    if semester:
        queryset = queryset.filter(enrollment__semester__icontains=semester)
    if search:
        queryset = queryset.filter(
            Q(invoice_no__icontains=search)
            | Q(enrollment__student__roll_no__icontains=search)
            | Q(enrollment__student__full_name__icontains=search)
            | Q(enrollment__course__name__icontains=search)
        )
    if status:
        queryset = queryset.filter(status=status)
    return queryset


def apply_common_payment_filters(queryset, request):
    academic_year = request.GET.get("academic_year", "").strip()
    semester = request.GET.get("semester", "").strip()
    search = request.GET.get("search", "").strip()
    mode = request.GET.get("mode", "").strip()

    if academic_year:
        queryset = queryset.filter(invoice__enrollment__course__academic_year__icontains=academic_year)
    if semester:
        queryset = queryset.filter(invoice__enrollment__semester__icontains=semester)
    if search:
        queryset = queryset.filter(
            Q(receipt_no__icontains=search)
            | Q(invoice__invoice_no__icontains=search)
            | Q(invoice__enrollment__student__roll_no__icontains=search)
            | Q(invoice__enrollment__student__full_name__icontains=search)
        )
    if mode:
        queryset = queryset.filter(mode=mode)
    return queryset


class ReportDashboardView(ReportsAccessMixin, TemplateView):
    template_name = "reports/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        invoices = Invoice.objects.select_related("enrollment__student", "enrollment__course")
        payments = Payment.objects.select_related("invoice")
        students = Student.objects.all()

        total_billed = to_decimal(invoices.aggregate(total=Sum("total_amount"))["total"])
        total_collected = to_decimal(payments.filter(status="APPROVED").aggregate(total=Sum("amount_paid"))["total"])
        total_outstanding = to_decimal(invoices.aggregate(total=Sum("outstanding_amount"))["total"])
        overdue_count = invoices.filter(
            due_date__lt=timezone.now().date(),
            outstanding_amount__gt=0,
            status__in=["ISSUED", "PARTIALLY_PAID"],
        ).count()

        monthly_collection = (
            payments.filter(status="APPROVED")
            .annotate(month=TruncMonth("paid_at"))
            .values("month")
            .annotate(total=Sum("amount_paid"))
            .order_by("-month")[:6]
        )

        context.update(
            {
                "student_count": students.count(),
                "active_student_count": students.filter(status="ACTIVE").count(),
                "invoice_count": invoices.count(),
                "payment_count": payments.count(),
                "total_billed": total_billed,
                "total_collected": total_collected,
                "total_outstanding": total_outstanding,
                "overdue_count": overdue_count,
                "recent_invoices": invoices.order_by("-created_at")[:10],
                "recent_payments": payments.order_by("-paid_at")[:10],
                "monthly_collection": list(reversed(list(monthly_collection))),
            }
        )
        return context


class CollectionReportView(ReportsAccessMixin, TemplateView):
    template_name = "reports/collections.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        payments = Payment.objects.select_related(
            "invoice__enrollment__student",
            "invoice__enrollment__course",
            "collected_by",
        ).filter(status="APPROVED").order_by("-paid_at")
        payments = apply_common_payment_filters(payments, self.request)

        total_collected = to_decimal(payments.aggregate(total=Sum("amount_paid"))["total"])
        by_mode = (
            payments.values("mode")
            .annotate(total=Sum("amount_paid"), count=Count("id"))
            .order_by("-total")
        )

        context.update(
            {
                "payments": payments[:100],
                "total_collected": total_collected,
                "payment_count": payments.count(),
                "by_mode": by_mode,
                "mode_choices": Payment.MODE_CHOICES,
                "current_search": self.request.GET.get("search", ""),
                "current_academic_year": self.request.GET.get("academic_year", ""),
                "current_semester": self.request.GET.get("semester", ""),
                "current_mode": self.request.GET.get("mode", ""),
            }
        )
        return context


class CollectionExportView(ReportsAccessMixin, View):
    def get(self, request, *args, **kwargs):
        payments = Payment.objects.select_related(
            "invoice__enrollment__student",
            "invoice__enrollment__course",
        ).filter(status="APPROVED").order_by("-paid_at")
        payments = apply_common_payment_filters(payments, request)

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="collections_report.csv"'

        writer = csv.writer(response)
        writer.writerow(
            [
                "Receipt No",
                "Invoice No",
                "Student Roll No",
                "Student Name",
                "Course",
                "Amount",
                "Mode",
                "Paid At",
            ]
        )
        for payment in payments:
            writer.writerow(
                [
                    payment.receipt_no,
                    payment.invoice.invoice_no,
                    payment.student.roll_no,
                    payment.student.full_name,
                    payment.invoice.enrollment.course.name,
                    payment.amount_paid,
                    payment.mode,
                    payment.paid_at,
                ]
            )
        return response


class OutstandingReportView(ReportsAccessMixin, TemplateView):
    template_name = "reports/outstanding.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        invoices = Invoice.objects.select_related(
            "enrollment__student",
            "enrollment__course",
        ).filter(outstanding_amount__gt=0).order_by("-due_date")
        invoices = apply_common_invoice_filters(invoices, self.request)

        report_type = self.request.GET.get("report_type", "all").strip()
        today = timezone.now().date()
        if report_type == "overdue":
            invoices = invoices.filter(due_date__lt=today)
        elif report_type == "current":
            invoices = invoices.filter(due_date__gte=today)

        total_outstanding = to_decimal(invoices.aggregate(total=Sum("outstanding_amount"))["total"])

        context.update(
            {
                "invoices": invoices[:100],
                "invoice_count": invoices.count(),
                "total_outstanding": total_outstanding,
                "report_type": report_type,
                "status_choices": Invoice.STATUS_CHOICES,
                "current_search": self.request.GET.get("search", ""),
                "current_academic_year": self.request.GET.get("academic_year", ""),
                "current_semester": self.request.GET.get("semester", ""),
                "current_status": self.request.GET.get("status", ""),
            }
        )
        return context


class OutstandingExportView(ReportsAccessMixin, View):
    def get(self, request, *args, **kwargs):
        invoices = Invoice.objects.select_related(
            "enrollment__student",
            "enrollment__course",
        ).filter(outstanding_amount__gt=0).order_by("-due_date")
        invoices = apply_common_invoice_filters(invoices, request)

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="outstanding_report.csv"'

        writer = csv.writer(response)
        writer.writerow(
            [
                "Invoice No",
                "Student Roll No",
                "Student Name",
                "Course",
                "Due Date",
                "Total Amount",
                "Paid Amount",
                "Outstanding Amount",
                "Status",
            ]
        )
        for invoice in invoices:
            writer.writerow(
                [
                    invoice.invoice_no,
                    invoice.student.roll_no,
                    invoice.student.full_name,
                    invoice.enrollment.course.name,
                    invoice.due_date,
                    invoice.total_amount,
                    invoice.paid_amount,
                    invoice.outstanding_amount,
                    invoice.status,
                ]
            )
        return response


class FeeAnalysisReportView(ReportsAccessMixin, TemplateView):
    template_name = "reports/fee_analysis.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        fee_lines = InvoiceLine.objects.select_related("invoice__enrollment__course").filter(line_type="FEE")

        by_description = (
            fee_lines.values("description")
            .annotate(total=Sum("amount"), count=Count("id"))
            .order_by("-total")
        )
        by_course = (
            fee_lines.values("invoice__enrollment__course__name")
            .annotate(total=Sum("amount"), count=Count("id"))
            .order_by("-total")
        )

        context.update(
            {
                "fee_line_count": fee_lines.count(),
                "total_fee_amount": to_decimal(fee_lines.aggregate(total=Sum("amount"))["total"]),
                "by_description": by_description[:25],
                "by_course": by_course[:25],
            }
        )
        return context


class StudentSummaryReportView(ReportsAccessMixin, TemplateView):
    template_name = "reports/student_summary.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        students = Student.objects.all().order_by("roll_no")

        status_filter = self.request.GET.get("student_status", "").strip()
        academic_year = self.request.GET.get("academic_year", "").strip()
        semester = self.request.GET.get("semester", "").strip()
        search = self.request.GET.get("search", "").strip()

        if status_filter:
            students = students.filter(status=status_filter)
        if search:
            students = students.filter(Q(roll_no__icontains=search) | Q(full_name__icontains=search))
        if academic_year:
            students = students.filter(enrollments__course__academic_year__icontains=academic_year).distinct()
        if semester:
            students = students.filter(enrollments__semester__icontains=semester).distinct()

        rows = []
        for student in students[:100]:
            student_invoices = Invoice.objects.filter(enrollment__student=student)
            student_payments = Payment.objects.filter(invoice__enrollment__student=student, status="APPROVED")
            rows.append(
                {
                    "student": student,
                    "enrollment_count": student.enrollments.count(),
                    "invoice_count": student_invoices.count(),
                    "payment_count": student_payments.count(),
                    "total_billed": to_decimal(student_invoices.aggregate(total=Sum("total_amount"))["total"]),
                    "total_paid": to_decimal(student_payments.aggregate(total=Sum("amount_paid"))["total"]),
                    "total_outstanding": to_decimal(student_invoices.aggregate(total=Sum("outstanding_amount"))["total"]),
                }
            )

        context.update(
            {
                "student_rows": rows,
                "student_count": students.count(),
                "current_search": self.request.GET.get("search", ""),
                "current_academic_year": academic_year,
                "current_semester": semester,
                "current_student_status": status_filter,
                "student_status_choices": Student._meta.get_field("status").choices,
            }
        )
        return context


class DiscountReportView(ReportsAccessMixin, TemplateView):
    template_name = "reports/discounts.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        applications = InvoiceDiscount.objects.select_related(
            "discount",
            "invoice__enrollment__student",
            "invoice__enrollment__course",
            "approved_by",
        ).order_by("-applied_at")

        total_discount_amount = to_decimal(applications.aggregate(total=Sum("applied_amount"))["total"])
        by_discount = (
            applications.values("discount__name")
            .annotate(total=Sum("applied_amount"), count=Count("id"))
            .order_by("-total")
        )

        context.update(
            {
                "applications": applications[:100],
                "application_count": applications.count(),
                "total_discount_amount": total_discount_amount,
                "by_discount": by_discount[:25],
            }
        )
        return context


class PenaltyReportView(ReportsAccessMixin, TemplateView):
    template_name = "reports/penalties.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        penalties = InvoiceLine.objects.select_related(
            "invoice__enrollment__student",
            "invoice__enrollment__course",
            "created_by",
        ).filter(line_type="PENALTY").order_by("-created_at")

        total_penalty_amount = to_decimal(penalties.aggregate(total=Sum("amount"))["total"])
        by_invoice = (
            penalties.values("invoice__invoice_no")
            .annotate(total=Sum("amount"), count=Count("id"))
            .order_by("-total")
        )

        context.update(
            {
                "penalties": penalties[:100],
                "penalty_count": penalties.count(),
                "total_penalty_amount": total_penalty_amount,
                "by_invoice": by_invoice[:25],
            }
        )
        return context


class FinancialSummaryView(ReportsAccessMixin, TemplateView):
    template_name = "reports/financial_summary.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        invoices = Invoice.objects.all()
        payments = Payment.objects.filter(status="APPROVED")
        discounts = InvoiceDiscount.objects.filter(status="APPROVED")
        penalties = InvoiceLine.objects.filter(line_type="PENALTY")

        context.update(
            {
                "gross_billed": to_decimal(invoices.aggregate(total=Sum("total_amount"))["total"]),
                "gross_collected": to_decimal(payments.aggregate(total=Sum("amount_paid"))["total"]),
                "gross_outstanding": to_decimal(invoices.aggregate(total=Sum("outstanding_amount"))["total"]),
                "gross_discounts": to_decimal(discounts.aggregate(total=Sum("applied_amount"))["total"]),
                "gross_penalties": to_decimal(penalties.aggregate(total=Sum("amount"))["total"]),
                "invoice_count": invoices.count(),
                "payment_count": payments.count(),
            }
        )
        return context


class MonthlyReportView(ReportsAccessMixin, TemplateView):
    template_name = "reports/monthly_report.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        invoice_months = (
            Invoice.objects.annotate(month=TruncMonth("invoice_date"))
            .values("month")
            .annotate(
                billed=Sum("total_amount"),
                outstanding=Sum("outstanding_amount"),
                invoice_count=Count("id"),
            )
            .order_by("-month")[:12]
        )
        payment_months = (
            Payment.objects.filter(status="APPROVED")
            .annotate(month=TruncMonth("paid_at"))
            .values("month")
            .annotate(collected=Sum("amount_paid"), payment_count=Count("id"))
            .order_by("-month")[:12]
        )

        payment_map = {row["month"]: row for row in payment_months}
        rows = []
        for row in reversed(list(invoice_months)):
            pay_row = payment_map.get(row["month"], {})
            rows.append(
                {
                    "month": row["month"],
                    "billed": to_decimal(row["billed"]),
                    "collected": to_decimal(pay_row.get("collected")),
                    "outstanding": to_decimal(row["outstanding"]),
                    "invoice_count": row["invoice_count"],
                    "payment_count": pay_row.get("payment_count", 0),
                }
            )

        context["monthly_rows"] = rows
        return context
