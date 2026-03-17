import json

from django.contrib import messages
from home.mixins import NotificationAccessMixin, NotificationTemplateManageMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import ListView, CreateView, UpdateView, DetailView, TemplateView, DeleteView

from academics.models import Enrollment
from billing.models import Invoice, Payment
from students.models import Student
from .forms import (
    NotificationTemplateForm,
    NotificationLogSearchForm,
    SendNotificationForm,
    BulkNotificationForm,
    SendInvoiceNotificationForm,
    SendPaymentNotificationForm,
)
from .models import NotificationTemplate, NotificationLog
from .services import NotificationService


class NotificationListView(NotificationAccessMixin, TemplateView):
    template_name = "notifications/notification_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["template_count"] = NotificationTemplate.objects.count()
        context["active_template_count"] = NotificationTemplate.objects.filter(is_active=True).count()
        context["log_count"] = NotificationLog.objects.count()
        context["pending_count"] = NotificationLog.objects.filter(status="PENDING").count()
        context["failed_count"] = NotificationLog.objects.filter(status="FAILED").count()
        context["recent_logs"] = NotificationLog.objects.select_related("student", "template").all()[:10]
        return context


class EmailTemplateListView(NotificationTemplateManageMixin, ListView):
    model = NotificationTemplate
    template_name = "notifications/template_list.html"
    context_object_name = "templates"
    paginate_by = 20

    def get_queryset(self):
        queryset = NotificationTemplate.objects.all().order_by("event_type", "channel", "name")
        q = self.request.GET.get("q", "").strip()
        event_type = self.request.GET.get("event_type", "").strip()
        channel = self.request.GET.get("channel", "").strip()
        is_active = self.request.GET.get("is_active", "").strip()

        if q:
            queryset = queryset.filter(
                Q(name__icontains=q)
                | Q(template_code__icontains=q)
                | Q(subject_template__icontains=q)
                | Q(body_template__icontains=q)
            )
        if event_type:
            queryset = queryset.filter(event_type=event_type)
        if channel:
            queryset = queryset.filter(channel=channel)
        if is_active in {"true", "false"}:
            queryset = queryset.filter(is_active=(is_active == "true"))

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["event_type_choices"] = NotificationTemplate.EVENT_TYPE_CHOICES
        context["channel_choices"] = NotificationTemplate.CHANNEL_CHOICES
        context["current_q"] = self.request.GET.get("q", "")
        context["current_event_type"] = self.request.GET.get("event_type", "")
        context["current_channel"] = self.request.GET.get("channel", "")
        context["current_is_active"] = self.request.GET.get("is_active", "")
        return context


class EmailTemplateCreateView(NotificationTemplateManageMixin, CreateView):
    model = NotificationTemplate
    form_class = NotificationTemplateForm
    template_name = "notifications/template_form.html"
    success_url = reverse_lazy("notifications:template_list")

    def form_valid(self, form):
        messages.success(self.request, "Notification template created successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class EmailTemplateDetailView(NotificationTemplateManageMixin, DetailView):
    model = NotificationTemplate
    template_name = "notifications/template_detail.html"
    context_object_name = "template"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["recent_logs"] = self.object.logs.select_related("student").all()[:20]
        sample_context = {
            "student_name": "John Doe",
            "student_roll_no": "STU001",
            "invoice_number": "INV-001",
            "payment_amount": "500.00",
            "currency": "USD",
            "current_date": timezone.now().strftime("%Y-%m-%d"),
        }
        try:
            context["sample_subject"] = self.object.render_subject(sample_context)
            context["sample_body"] = self.object.render_body(sample_context)
        except Exception:
            context["sample_subject"] = "Could not render sample subject with current placeholders."
            context["sample_body"] = "Could not render sample body with current placeholders."
        return context


class EmailTemplateUpdateView(NotificationTemplateManageMixin, UpdateView):
    model = NotificationTemplate
    form_class = NotificationTemplateForm
    template_name = "notifications/template_form.html"
    success_url = reverse_lazy("notifications:template_list")

    def form_valid(self, form):
        messages.success(self.request, "Notification template updated successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class NotificationLogListView(NotificationAccessMixin, ListView):
    model = NotificationLog
    template_name = "notifications/log_list.html"
    context_object_name = "logs"
    paginate_by = 20

    def get_queryset(self):
        queryset = NotificationLog.objects.select_related("student", "template", "invoice", "payment", "created_by").all()
        self.search_form = NotificationLogSearchForm(self.request.GET or None)

        if self.search_form.is_valid():
            search_query = self.search_form.cleaned_data.get("search_query")
            channel = self.search_form.cleaned_data.get("channel")
            status = self.search_form.cleaned_data.get("status")
            date_from = self.search_form.cleaned_data.get("date_from")
            date_to = self.search_form.cleaned_data.get("date_to")

            if search_query:
                queryset = queryset.filter(
                    Q(student__roll_no__icontains=search_query)
                    | Q(student__full_name__icontains=search_query)
                    | Q(recipient_email__icontains=search_query)
                    | Q(subject__icontains=search_query)
                )
            if channel:
                queryset = queryset.filter(channel=channel)
            if status:
                queryset = queryset.filter(status=status)
            if date_from:
                queryset = queryset.filter(created_at__date__gte=date_from)
            if date_to:
                queryset = queryset.filter(created_at__date__lte=date_to)

        return queryset.order_by("-created_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = getattr(self, "search_form", NotificationLogSearchForm())
        return context


class NotificationLogDetailView(NotificationAccessMixin, DetailView):
    model = NotificationLog
    template_name = "notifications/log_detail.html"
    context_object_name = "log"


class SendNotificationView(NotificationAccessMixin, View):
    template_name = "notifications/send_form.html"
    form_class = SendNotificationForm

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, {"form": self.form_class()})

    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST)
        if form.is_valid():
            student = form.cleaned_data["student"]
            template = form.cleaned_data.get("template")
            subject = form.cleaned_data.get("subject")
            message = form.cleaned_data.get("message")
            context_data = form.cleaned_data.get("context_data")

            if not student.email:
                form.add_error("student", "Selected student has no email address configured.")
            else:
                try:
                    if template:
                        extra_context = json.loads(context_data) if context_data else {}
                        base_context = NotificationService._build_context(student=student)
                        merged_context = {**base_context, **extra_context}
                        rendered_subject = template.render_subject(merged_context)
                        rendered_body = template.render_body(merged_context)
                        NotificationService.send_custom_notification(
                            student=student,
                            subject=rendered_subject,
                            message=rendered_body,
                            created_by=request.user,
                        )
                    else:
                        NotificationService.send_custom_notification(
                            student=student,
                            subject=subject,
                            message=message,
                            created_by=request.user,
                        )
                    messages.success(request, "Notification sent successfully.")
                    return redirect("notifications:log_list")
                except Exception as exc:
                    form.add_error(None, str(exc))

        messages.error(request, "Please correct the errors below.")
        return render(request, self.template_name, {"form": form})


class BulkNotificationView(NotificationAccessMixin, View):
    template_name = "notifications/bulk_form.html"
    form_class = BulkNotificationForm

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, {"form": self.form_class()})

    def _get_students(self, recipient_group, academic_year="", semester=""):
        students = Student.objects.all()

        if recipient_group == "active_students":
            return students.filter(status="ACTIVE").distinct()

        if recipient_group == "enrolled_current_semester":
            enrollment_qs = Enrollment.objects.filter(status="ENROLLED")
            if academic_year:
                enrollment_qs = enrollment_qs.filter(course__academic_year__icontains=academic_year)
            if semester:
                enrollment_qs = enrollment_qs.filter(semester__icontains=semester)
            return students.filter(enrollments__in=enrollment_qs).distinct()

        if recipient_group == "outstanding_invoices":
            invoice_qs = Invoice.objects.filter(outstanding_amount__gt=0)
            if academic_year:
                invoice_qs = invoice_qs.filter(enrollment__course__academic_year__icontains=academic_year)
            if semester:
                invoice_qs = invoice_qs.filter(enrollment__semester__icontains=semester)
            return students.filter(enrollments__in=invoice_qs.values("enrollment_id")).distinct()

        if recipient_group == "overdue_payments":
            invoice_qs = Invoice.objects.filter(
                outstanding_amount__gt=0,
                due_date__lt=timezone.now().date(),
                status__in=["ISSUED", "PARTIALLY_PAID"],
            )
            if academic_year:
                invoice_qs = invoice_qs.filter(enrollment__course__academic_year__icontains=academic_year)
            if semester:
                invoice_qs = invoice_qs.filter(enrollment__semester__icontains=semester)
            return students.filter(enrollments__in=invoice_qs.values("enrollment_id")).distinct()

        return students.none()

    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST)
        if form.is_valid():
            template = form.cleaned_data.get("template")
            recipient_group = form.cleaned_data["recipient_group"]
            academic_year = form.cleaned_data.get("academic_year")
            semester = form.cleaned_data.get("semester")
            subject = form.cleaned_data.get("subject")
            message = form.cleaned_data.get("message")
            test_mode = form.cleaned_data.get("test_mode")

            students = self._get_students(recipient_group, academic_year, semester)
            students = students.exclude(email__isnull=True).exclude(email__exact="")

            if test_mode:
                students = students[:3]

            sent_count = 0
            failed_count = 0
            for student in students:
                try:
                    if template:
                        ctx = NotificationService._build_context(student=student)
                        rendered_subject = template.render_subject(ctx)
                        rendered_body = template.render_body(ctx)
                        NotificationService.send_custom_notification(
                            student=student,
                            subject=rendered_subject,
                            message=rendered_body,
                            created_by=request.user,
                        )
                    else:
                        NotificationService.send_custom_notification(
                            student=student,
                            subject=subject,
                            message=message,
                            created_by=request.user,
                        )
                    sent_count += 1
                except Exception:
                    failed_count += 1

            mode_text = "test mode" if test_mode else "live mode"
            messages.success(
                request,
                f"Bulk notification completed in {mode_text}. Sent: {sent_count}, Failed: {failed_count}.",
            )
            return redirect("notifications:log_list")

        messages.error(request, "Please correct the errors below.")
        return render(request, self.template_name, {"form": form})


class SendInvoiceNotificationView(NotificationAccessMixin, View):
    template_name = "notifications/send_invoice.html"
    form_class = SendInvoiceNotificationForm

    def get_initial(self):
        initial = {}
        invoice_id = self.kwargs.get("invoice_id")
        if invoice_id:
            initial["invoice"] = get_object_or_404(Invoice, pk=invoice_id)
        return initial

    def get(self, request, *args, **kwargs):
        form = self.form_class(initial=self.get_initial())
        return render(request, self.template_name, {"form": form})

    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST)
        if form.is_valid():
            invoice = form.cleaned_data["invoice"]
            if not invoice.student.email:
                form.add_error("invoice", "The student on this invoice has no email configured.")
            else:
                try:
                    log = NotificationService.queue_notification(
                        event_type="INVOICE_ISSUED",
                        student=invoice.student,
                        invoice=invoice,
                        created_by=request.user,
                    )
                    if not log:
                        form.add_error(None, "No active INVOICE_ISSUED email template was found or the student has no email.")
                    else:
                        messages.success(request, "Invoice notification queued/sent successfully.")
                        return redirect("notifications:log_detail", pk=log.pk)
                except Exception as exc:
                    form.add_error(None, str(exc))

        messages.error(request, "Please correct the errors below.")
        return render(request, self.template_name, {"form": form})


class SendPaymentNotificationView(NotificationAccessMixin, View):
    template_name = "notifications/send_payment.html"
    form_class = SendPaymentNotificationForm

    def get_initial(self):
        initial = {}
        payment_id = self.kwargs.get("payment_id")
        if payment_id:
            initial["payment"] = get_object_or_404(Payment, pk=payment_id)
        return initial

    def get(self, request, *args, **kwargs):
        form = self.form_class(initial=self.get_initial())
        return render(request, self.template_name, {"form": form})

    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST)
        if form.is_valid():
            payment = form.cleaned_data["payment"]
            if not payment.student.email:
                form.add_error("payment", "The student on this payment has no email configured.")
            else:
                try:
                    log = NotificationService.queue_notification(
                        event_type="PAYMENT_RECEIVED",
                        student=payment.student,
                        invoice=payment.invoice,
                        payment=payment,
                        created_by=request.user,
                    )
                    if not log:
                        form.add_error(None, "No active PAYMENT_RECEIVED email template was found or the student has no email.")
                    else:
                        messages.success(request, "Payment notification queued/sent successfully.")
                        return redirect("notifications:log_detail", pk=log.pk)
                except Exception as exc:
                    form.add_error(None, str(exc))

        messages.error(request, "Please correct the errors below.")
        return render(request, self.template_name, {"form": form})

class EmailTemplateDeleteView(NotificationTemplateManageMixin, DeleteView):
    model = NotificationTemplate
    template_name = "notifications/template_confirm_delete.html"
    success_url = reverse_lazy("notifications:template_list")

    def form_valid(self, form):
        messages.success(self.request, "Notification template deleted successfully.")
        return super().form_valid(form)