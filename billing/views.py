from decimal import Decimal
from django.db.models.functions import Coalesce
from django.contrib import messages
from home.mixins import (
    ApprovalRequiredMixin,
    BillingAccessMixin,
    BillingManageMixin,
    CashierMixin,
    StudentOnlyMixin,
)
from django.core.exceptions import ValidationError
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import (
    ListView,
    CreateView,
    UpdateView,
    DeleteView,
    DetailView,
)
from django.contrib.auth.mixins import LoginRequiredMixin
from home.mixins import ROLE_STUDENT, user_has_any_role

from .forms import (
    InvoiceForm,
    PaymentForm,
    InvoiceSearchForm,
    PaymentSearchForm,
    FeeItemForm,
    DiscountForm,
    PenaltyForm,
    PenaltyEditForm,
    ApprovalRequestForm,
    ApprovalDecisionForm,
    DiscountApplyForm,
)
from .models import (
    Invoice,
    Payment,
    InvoiceLine,
    FeeItem,
    Discount,
    PaymentApprovalRequest,
    InvoiceDiscount,
    ApprovalAction,
)
from .services import BillingService, ApprovalService


def user_in_groups(user, *group_names):
    return user.is_superuser or user.groups.filter(name__in=group_names).exists()


class InvoiceListView(BillingAccessMixin, ListView):
    model = Invoice
    template_name = "billing/invoice_list.html"
    context_object_name = "invoices"
    paginate_by = 20

    def get_queryset(self):
        queryset = (
            Invoice.objects.select_related("enrollment__student", "enrollment__course")
            .all()
            .order_by("-created_at")
        )
        self.search_form = InvoiceSearchForm(self.request.GET or None)

        if self.search_form.is_valid():
            search_query = self.search_form.cleaned_data.get("search_query")
            status = self.search_form.cleaned_data.get("status")
            academic_year = self.search_form.cleaned_data.get("academic_year")
            semester = self.search_form.cleaned_data.get("semester")

            if search_query:
                queryset = queryset.filter(
                    Q(invoice_no__icontains=search_query)
                    | Q(enrollment__student__roll_no__icontains=search_query)
                    | Q(enrollment__student__full_name__icontains=search_query)
                    | Q(enrollment__course__course_code__icontains=search_query)
                    | Q(enrollment__course__name__icontains=search_query)
                )

            if status:
                queryset = queryset.filter(status=status)

            if academic_year:
                queryset = queryset.filter(
                    enrollment__course__academic_year__icontains=academic_year
                )

            if semester:
                queryset = queryset.filter(enrollment__semester__icontains=semester)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = getattr(self, "search_form", InvoiceSearchForm())
        context["total_invoices"] = Invoice.objects.count()
        context["issued_invoices"] = Invoice.objects.filter(status="ISSUED").count()
        context["paid_invoices"] = Invoice.objects.filter(status="PAID").count()
        return context


class StudentInvoiceListView(StudentOnlyMixin, ListView):
    model = Invoice
    template_name = "billing/student_invoice_list.html"
    context_object_name = "invoices"
    paginate_by = 20
    success_url = reverse_lazy("billing:my-invoices")

    def get_queryset(self):
        student = getattr(self.request.user, "student_profile", None)

        if not student:
            return Invoice.objects.none()

        qs = Invoice.objects.filter(students=student).order_by("-id")
        return qs


class InvoiceCreateView(BillingManageMixin, CreateView):
    model = Invoice
    form_class = InvoiceForm
    template_name = "billing/invoice_form.html"
    success_url = reverse_lazy("billing:invoice_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        BillingService.add_invoice_line(
            invoice=self.object,
            description=form.cleaned_data["line_description"],
            amount=form.cleaned_data["line_amount"],
            quantity=1,
            line_type="FEE",
            is_manual=True,
            created_by=self.request.user,
        )
        messages.success(self.request, "Invoice created successfully.")
        return response

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class InvoiceUpdateView(BillingManageMixin, UpdateView):
    model = Invoice
    form_class = InvoiceForm
    template_name = "billing/invoice_form.html"
    success_url = reverse_lazy("billing:invoice_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        first_fee_line = (
            self.object.lines.filter(line_type="FEE").order_by("created_at").first()
        )
        if first_fee_line:
            first_fee_line.description = form.cleaned_data["line_description"]
            first_fee_line.amount = form.cleaned_data["line_amount"]
            first_fee_line.quantity = 1
            first_fee_line.save()
        else:
            BillingService.add_invoice_line(
                invoice=self.object,
                description=form.cleaned_data["line_description"],
                amount=form.cleaned_data["line_amount"],
                quantity=1,
                line_type="FEE",
                is_manual=True,
                created_by=self.request.user,
            )

        BillingService.recalc_invoice(self.object)
        messages.success(self.request, "Invoice updated successfully.")
        return response

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class InvoiceDetailView(BillingAccessMixin, DetailView):
    model = Invoice
    template_name = "billing/invoice_detail.html"
    context_object_name = "invoice"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["lines"] = self.object.lines.all().order_by("created_at")
        context["payments"] = (
            self.object.payments.select_related("collected_by")
            .all()
            .order_by("-paid_at")
        )
        context["approval_requests"] = (
            self.object.approval_requests.select_related("decided_by")
            .all()
            .order_by("-requested_at")
        )
        context["applied_discounts"] = self.object.applied_discounts.select_related(
            "discount", "approved_by"
        ).all()
        return context


class InvoiceDeleteView(BillingManageMixin, DeleteView):
    model = Invoice
    template_name = "billing/invoice_confirm_delete.html"
    success_url = reverse_lazy("billing:invoice_list")

    def form_valid(self, form):
        messages.success(self.request, "Invoice deleted successfully.")
        return super().form_valid(form)


class InvoiceApproveView(ApprovalRequiredMixin, View):
    template_name = "billing/invoice_approve.html"

    def get_object(self):
        return get_object_or_404(
            Invoice.objects.select_related("enrollment__student", "enrollment__course"),
            pk=self.kwargs["pk"],
        )

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, {"invoice": self.get_object()})

    def post(self, request, *args, **kwargs):
        invoice = self.get_object()
        if not invoice.lines.exists():
            messages.error(
                request, "Invoice must have at least one line before approval."
            )
            return redirect("billing:invoice_detail", pk=invoice.pk)

        try:
            BillingService.issue_invoice(invoice, request.user)
            messages.success(request, "Invoice approved and issued successfully.")
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
        return redirect("billing:invoice_detail", pk=invoice.pk)


class InvoicePDFView(BillingAccessMixin, DetailView):
    model = Invoice
    template_name = "billing/invoice_pdf.html"
    context_object_name = "invoice"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["lines"] = self.object.lines.all().order_by("created_at")
        context["payments"] = self.object.payments.all().order_by("-paid_at")
        return context


class PaymentListView(BillingAccessMixin, ListView):
    model = Payment
    template_name = "billing/payment_list.html"
    context_object_name = "payments"
    paginate_by = 20

    def get_queryset(self):
        queryset = (
            Payment.objects.select_related(
                "invoice__enrollment__student",
                "invoice__enrollment__course",
                "approval_request",
                "collected_by",
            )
            .all()
            .order_by("-paid_at")
        )
        self.search_form = PaymentSearchForm(self.request.GET or None)

        if self.search_form.is_valid():
            search_query = self.search_form.cleaned_data.get("search_query")
            status = self.search_form.cleaned_data.get("status")
            mode = self.search_form.cleaned_data.get("mode")
            date_from = self.search_form.cleaned_data.get("date_from")
            date_to = self.search_form.cleaned_data.get("date_to")

            if search_query:
                queryset = queryset.filter(
                    Q(receipt_no__icontains=search_query)
                    | Q(reference_no__icontains=search_query)
                    | Q(invoice__invoice_no__icontains=search_query)
                    | Q(invoice__enrollment__student__roll_no__icontains=search_query)
                    | Q(invoice__enrollment__student__full_name__icontains=search_query)
                )

            if status:
                queryset = queryset.filter(status=status)
            if mode:
                queryset = queryset.filter(mode=mode)
            if date_from:
                queryset = queryset.filter(paid_at__date__gte=date_from)
            if date_to:
                queryset = queryset.filter(paid_at__date__lte=date_to)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = getattr(self, "search_form", PaymentSearchForm())
        context["total_payments"] = Payment.objects.count()
        context["approved_payments"] = Payment.objects.filter(status="APPROVED").count()
        context["cancelled_payments"] = Payment.objects.filter(
            status="CANCELLED"
        ).count()
        return context


class PaymentCreateView(CashierMixin, CreateView):
    model = Payment
    form_class = PaymentForm
    template_name = "billing/payment_form.html"
    success_url = reverse_lazy("billing:payment_list")

    def form_valid(self, form):
        self.object = form.save(commit=False)
        self.object.collected_by = self.request.user
        self.object.status = "APPROVED"
        self.object.save()

        if self.object.approval_request:
            self.object.approval_request.used_amount += self.object.amount_paid
            self.object.approval_request.save(update_fields=["used_amount"])
            ApprovalAction.objects.create(
                approval_request=self.object.approval_request,
                actor_user=self.request.user,
                action="USED",
                comment=f"Used for payment {self.object.receipt_no}: {self.object.amount_paid}",
            )

        BillingService.recalc_invoice(self.object.invoice)
        messages.success(self.request, "Payment recorded successfully.")
        return redirect(self.success_url)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class PaymentUpdateView(CashierMixin, UpdateView):
    model = Payment
    form_class = PaymentForm
    template_name = "billing/payment_form.html"
    success_url = reverse_lazy("billing:payment_list")

    def form_valid(self, form):
        old_payment = Payment.objects.get(pk=self.object.pk)
        response = super().form_valid(form)

        if (
            old_payment.approval_request
            and old_payment.approval_request_id != self.object.approval_request_id
        ):
            old_payment.approval_request.used_amount -= old_payment.amount_paid
            old_payment.approval_request.save(update_fields=["used_amount"])

        if self.object.approval_request:
            adjusted = self.object.approval_request.used_amount
            if old_payment.approval_request_id == self.object.approval_request_id:
                adjusted = adjusted - old_payment.amount_paid + self.object.amount_paid
            else:
                adjusted = adjusted + self.object.amount_paid
            self.object.approval_request.used_amount = adjusted
            self.object.approval_request.save(update_fields=["used_amount"])

        BillingService.recalc_invoice(self.object.invoice)
        messages.success(self.request, "Payment updated successfully.")
        return response

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class PaymentDetailView(BillingAccessMixin, DetailView):
    model = Payment
    template_name = "billing/payment_detail.html"
    context_object_name = "payment"


class PaymentDeleteView(CashierMixin, DeleteView):
    model = Payment
    template_name = "billing/payment_confirm_delete.html"
    success_url = reverse_lazy("billing:payment_list")

    def form_valid(self, form):
        payment = self.get_object()
        invoice = payment.invoice
        if payment.approval_request:
            payment.approval_request.used_amount -= payment.amount_paid
            payment.approval_request.save(update_fields=["used_amount"])
        response = super().form_valid(form)
        BillingService.recalc_invoice(invoice)
        messages.success(self.request, "Payment deleted successfully.")
        return response


class PaymentApproveView(ApprovalRequiredMixin, View):
    template_name = "billing/payment_approve.html"

    def get_object(self):
        return get_object_or_404(
            Payment.objects.select_related(
                "invoice__enrollment__student",
                "invoice__enrollment__course",
                "approval_request",
                "collected_by",
            ),
            pk=self.kwargs["pk"],
        )

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, {"payment": self.get_object()})

    def post(self, request, *args, **kwargs):
        payment = self.get_object()
        invoice = payment.invoice

        if payment.status == "APPROVED":
            messages.info(request, "Payment is already approved.")
            return redirect("billing:payment_detail", pk=payment.pk)

        # Approve payment
        payment.status = "APPROVED"
        payment.save(update_fields=["status"])

        # Recalculate invoice first if your service updates totals/balance
        BillingService.recalc_invoice(invoice)

        # Sum all approved payments for this invoice
        total_paid = Payment.objects.filter(
            invoice=invoice, status="APPROVED"
        ).aggregate(total=Coalesce(Sum("amount"), Decimal("0.00")))["total"]

        # Decide status based on invoice total
        invoice_total = (
            invoice.total_amount
        )  # change this if your field name is different

        if total_paid >= invoice_total:
            invoice.status = "PAID"
        elif total_paid > Decimal("0.00"):
            invoice.status = "PARTIALLY_PAID"
        else:
            invoice.status = "UNPAID"  # or "PENDING", depending on your choices

        invoice.save(update_fields=["status"])

        messages.success(request, "Payment approved successfully.")
        return redirect("billing:payment_detail", pk=payment.pk)


class FeeStructureListView(BillingManageMixin, ListView):
    model = FeeItem
    template_name = "billing/fee_list.html"
    context_object_name = "fees"
    paginate_by = 20

    def get_queryset(self):
        queryset = FeeItem.objects.all().order_by("category", "name")
        search_query = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "").strip()
        is_active = self.request.GET.get("is_active", "").strip()

        if search_query:
            queryset = queryset.filter(
                Q(item_code__icontains=search_query)
                | Q(name__icontains=search_query)
                | Q(description__icontains=search_query)
            )

        if category:
            queryset = queryset.filter(category=category)
        if is_active in {"true", "false"}:
            queryset = queryset.filter(is_active=(is_active == "true"))

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["category_choices"] = FeeItem._meta.get_field("category").choices
        context["current_q"] = self.request.GET.get("q", "")
        context["current_category"] = self.request.GET.get("category", "")
        context["current_is_active"] = self.request.GET.get("is_active", "")
        return context


class FeeStructureCreateView(BillingManageMixin, CreateView):
    model = FeeItem
    form_class = FeeItemForm
    template_name = "billing/fee_form.html"
    success_url = reverse_lazy("billing:fee_list")

    def form_valid(self, form):
        messages.success(self.request, "Fee structure created successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class FeeStructureUpdateView(BillingManageMixin, UpdateView):
    model = FeeItem
    form_class = FeeItemForm
    template_name = "billing/fee_form.html"
    success_url = reverse_lazy("billing:fee_list")

    def form_valid(self, form):
        messages.success(self.request, "Fee structure updated successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class DiscountListView(BillingManageMixin, ListView):
    model = Discount
    template_name = "billing/discount_list.html"
    context_object_name = "discounts"
    paginate_by = 20

    def get_queryset(self):
        queryset = Discount.objects.all().order_by("name")
        search_query = self.request.GET.get("q", "").strip()
        discount_type = self.request.GET.get("discount_type", "").strip()
        is_active = self.request.GET.get("is_active", "").strip()

        if search_query:
            queryset = queryset.filter(
                Q(name__icontains=search_query) | Q(description__icontains=search_query)
            )
        if discount_type:
            queryset = queryset.filter(discount_type=discount_type)
        if is_active in {"true", "false"}:
            queryset = queryset.filter(is_active=(is_active == "true"))

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["discount_type_choices"] = Discount.DISCOUNT_TYPE_CHOICES
        context["current_q"] = self.request.GET.get("q", "")
        context["current_discount_type"] = self.request.GET.get("discount_type", "")
        context["current_is_active"] = self.request.GET.get("is_active", "")
        return context


class DiscountCreateView(BillingManageMixin, CreateView):
    model = Discount
    form_class = DiscountForm
    template_name = "billing/discount_form.html"
    success_url = reverse_lazy("billing:discount_list")

    def form_valid(self, form):
        messages.success(self.request, "Discount created successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class DiscountUpdateView(BillingManageMixin, UpdateView):
    model = Discount
    form_class = DiscountForm
    template_name = "billing/discount_form.html"
    success_url = reverse_lazy("billing:discount_list")

    def form_valid(self, form):
        messages.success(self.request, "Discount updated successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class DiscountDetailView(BillingManageMixin, DetailView):
    model = Discount
    template_name = "billing/discount_detail.html"
    context_object_name = "discount"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["applications"] = self.object.applications.select_related(
            "invoice__enrollment__student", "approved_by"
        ).all()
        return context


class DiscountDeleteView(BillingManageMixin, DeleteView):
    model = Discount
    template_name = "billing/discount_confirm_delete.html"
    success_url = reverse_lazy("billing:discount_list")

    def form_valid(self, form):
        messages.success(self.request, "Discount deleted successfully.")
        return super().form_valid(form)


class DiscountApplyView(BillingManageMixin, View):
    template_name = "billing/apply_discount_form.html"
    form_class = DiscountApplyForm

    def get_initial(self):
        initial = {}
        invoice_pk = self.kwargs.get("invoice_pk")
        if invoice_pk:
            initial["invoice"] = get_object_or_404(Invoice, pk=invoice_pk)
        return initial

    def get(self, request, *args, **kwargs):
        form = self.form_class(initial=self.get_initial())
        return render(request, self.template_name, {"form": form})

    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST)
        if form.is_valid():
            try:
                invoice_discount = BillingService.apply_discount(
                    invoice=form.cleaned_data["invoice"],
                    discount_id=form.cleaned_data["discount"].id,
                    user=request.user,
                )
                if invoice_discount.status == "PENDING":
                    messages.success(
                        request, "Discount request created and is pending approval."
                    )
                else:
                    messages.success(request, "Discount applied successfully.")
                return redirect(
                    "billing:invoice_detail", pk=form.cleaned_data["invoice"].pk
                )
            except ValidationError as exc:
                form.add_error(None, "; ".join(exc.messages))
        messages.error(request, "Please correct the errors below.")
        return render(request, self.template_name, {"form": form})


class PenaltyListView(BillingManageMixin, ListView):
    model = InvoiceLine
    template_name = "billing/penalty_list.html"
    context_object_name = "penalties"
    paginate_by = 20

    def get_queryset(self):
        queryset = (
            InvoiceLine.objects.select_related(
                "invoice__enrollment__student",
                "invoice__enrollment__course",
                "created_by",
            )
            .filter(line_type="PENALTY")
            .order_by("-created_at")
        )
        search_query = self.request.GET.get("q", "").strip()
        if search_query:
            queryset = queryset.filter(
                Q(description__icontains=search_query)
                | Q(invoice__invoice_no__icontains=search_query)
                | Q(invoice__enrollment__student__roll_no__icontains=search_query)
                | Q(invoice__enrollment__student__full_name__icontains=search_query)
            )
        return queryset


class PenaltyCreateView(BillingManageMixin, View):
    template_name = "billing/penalty_form.html"
    form_class = PenaltyForm

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, {"form": self.form_class()})

    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST)
        if form.is_valid():
            try:
                BillingService.add_penalty(
                    invoice=form.cleaned_data["invoice"],
                    amount=form.cleaned_data["amount"],
                    reason=form.cleaned_data["reason"],
                    user=request.user,
                )
                messages.success(request, "Penalty added successfully.")
                return redirect("billing:penalty_list")
            except ValidationError as exc:
                form.add_error(None, "; ".join(exc.messages))
        messages.error(request, "Please correct the errors below.")
        return render(request, self.template_name, {"form": form})


class PenaltyDetailView(BillingManageMixin, DetailView):
    model = InvoiceLine
    template_name = "billing/penalty_detail.html"
    context_object_name = "penalty"

    def get_queryset(self):
        return InvoiceLine.objects.select_related(
            "invoice__enrollment__student", "invoice__enrollment__course", "created_by"
        ).filter(line_type="PENALTY")


class PenaltyUpdateView(BillingManageMixin, UpdateView):
    model = InvoiceLine
    form_class = PenaltyEditForm
    template_name = "billing/penalty_form.html"
    success_url = reverse_lazy("billing:penalty_list")

    def get_queryset(self):
        return InvoiceLine.objects.filter(line_type="PENALTY")

    def form_valid(self, form):
        response = super().form_valid(form)
        BillingService.recalc_invoice(self.object.invoice)
        messages.success(self.request, "Penalty updated successfully.")
        return response

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class PenaltyDeleteView(BillingManageMixin, DeleteView):
    model = InvoiceLine
    template_name = "billing/penalty_confirm_delete.html"
    success_url = reverse_lazy("billing:penalty_list")

    def get_queryset(self):
        return InvoiceLine.objects.filter(line_type="PENALTY")

    def form_valid(self, form):
        invoice = self.get_object().invoice
        response = super().form_valid(form)
        BillingService.recalc_invoice(invoice)
        messages.success(self.request, "Penalty deleted successfully.")
        return response


class ApprovalRequestListView(BillingAccessMixin, ListView):
    model = PaymentApprovalRequest
    template_name = "billing/approval_request_list.html"
    context_object_name = "approval_requests"
    paginate_by = 20

    def get_queryset(self):
        queryset = PaymentApprovalRequest.objects.select_related(
            "invoice__enrollment__student",
            "invoice__enrollment__course",
            "student",
            "decided_by",
        ).order_by("-requested_at")

        search_query = self.request.GET.get("q", "").strip()
        status = self.request.GET.get("status", "").strip()

        if search_query:
            queryset = queryset.filter(
                Q(invoice__invoice_no__icontains=search_query)
                | Q(student__roll_no__icontains=search_query)
                | Q(student__full_name__icontains=search_query)
                | Q(reason__icontains=search_query)
            )
        if status:
            queryset = queryset.filter(status=status)

        return queryset


class ApprovalRequestDetailView(BillingAccessMixin, DetailView):
    model = PaymentApprovalRequest
    template_name = "billing/approval_request_detail.html"
    context_object_name = "approval_request"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["actions"] = self.object.actions.select_related("actor_user").all()
        return context


class ApprovalRequestCreateView(CashierMixin, View):
    template_name = "billing/approval_request_form.html"
    form_class = ApprovalRequestForm

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, {"form": self.form_class()})

    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST)
        if form.is_valid():
            try:
                approval_request = ApprovalService.create_approval_request(
                    invoice=form.cleaned_data["invoice"],
                    student=form.cleaned_data["invoice"].student,
                    requested_amount=form.cleaned_data["requested_amount"],
                    reason=form.cleaned_data["reason"],
                    valid_hours=form.cleaned_data["valid_hours"],
                )
                messages.success(request, "Approval request created successfully.")
                return redirect(
                    "billing:approval_request_detail", pk=approval_request.pk
                )
            except ValidationError as exc:
                form.add_error(None, "; ".join(exc.messages))

        messages.error(request, "Please correct the errors below.")
        return render(request, self.template_name, {"form": form})


class ApprovalRequestApproveView(ApprovalRequiredMixin, View):
    template_name = "billing/approval_request_decide.html"

    def get_object(self):
        return get_object_or_404(
            PaymentApprovalRequest.objects.select_related(
                "invoice__enrollment__student", "decided_by"
            ),
            pk=self.kwargs["pk"],
        )

    def get(self, request, *args, **kwargs):
        approval_request = self.get_object()
        form = ApprovalDecisionForm(
            initial={"approved_amount": approval_request.requested_amount}
        )
        return render(
            request,
            self.template_name,
            {"approval_request": approval_request, "form": form, "decision": "approve"},
        )

    def post(self, request, *args, **kwargs):
        approval_request = self.get_object()
        form = ApprovalDecisionForm(request.POST)
        if not user_in_groups(request.user, "ADMIN", "PRINCIPAL"):
            messages.error(request, "Only principal/admin users can approve requests.")
            return redirect("billing:approval_request_detail", pk=approval_request.pk)

        if form.is_valid():
            try:
                ApprovalService.approve_request(
                    approval_request=approval_request,
                    principal_user=request.user,
                    approved_amount=form.cleaned_data.get("approved_amount"),
                    comment=form.cleaned_data.get("comment"),
                )
                messages.success(request, "Approval request approved successfully.")
                return redirect(
                    "billing:approval_request_detail", pk=approval_request.pk
                )
            except ValidationError as exc:
                form.add_error(None, "; ".join(exc.messages))

        messages.error(request, "Please correct the errors below.")
        return render(
            request,
            self.template_name,
            {"approval_request": approval_request, "form": form, "decision": "approve"},
        )


class ApprovalRequestRejectView(ApprovalRequiredMixin, View):
    template_name = "billing/approval_request_decide.html"

    def get_object(self):
        return get_object_or_404(
            PaymentApprovalRequest.objects.select_related(
                "invoice__enrollment__student", "decided_by"
            ),
            pk=self.kwargs["pk"],
        )

    def get(self, request, *args, **kwargs):
        approval_request = self.get_object()
        form = ApprovalDecisionForm()
        return render(
            request,
            self.template_name,
            {"approval_request": approval_request, "form": form, "decision": "reject"},
        )

    def post(self, request, *args, **kwargs):
        approval_request = self.get_object()
        form = ApprovalDecisionForm(request.POST)
        if not user_in_groups(request.user, "ADMIN", "PRINCIPAL"):
            messages.error(request, "Only principal/admin users can reject requests.")
            return redirect("billing:approval_request_detail", pk=approval_request.pk)

        if form.is_valid():
            try:
                ApprovalService.reject_request(
                    approval_request=approval_request,
                    principal_user=request.user,
                    comment=form.cleaned_data.get("comment"),
                )
                messages.success(request, "Approval request rejected successfully.")
                return redirect(
                    "billing:approval_request_detail", pk=approval_request.pk
                )
            except ValidationError as exc:
                form.add_error(None, "; ".join(exc.messages))

        messages.error(request, "Please correct the errors below.")
        return render(
            request,
            self.template_name,
            {"approval_request": approval_request, "form": form, "decision": "reject"},
        )


class ApprovalRequestCancelView(CashierMixin, View):
    def post(self, request, *args, **kwargs):
        approval_request = get_object_or_404(
            PaymentApprovalRequest, pk=self.kwargs["pk"]
        )
        if approval_request.status != "PENDING":
            messages.error(request, "Only pending approval requests can be cancelled.")
            return redirect("billing:approval_request_detail", pk=approval_request.pk)

        approval_request.status = "CANCELLED"
        approval_request.save(update_fields=["status"])
        ApprovalAction.objects.create(
            approval_request=approval_request,
            actor_user=request.user,
            action="CANCELLED",
            comment="Cancelled from UI",
        )
        messages.success(request, "Approval request cancelled successfully.")
        return redirect("billing:approval_request_detail", pk=approval_request.pk)
