from django.urls import path
from . import views
from .views import StudentInvoiceListView

app_name = "billing"

urlpatterns = [
    path("", views.InvoiceListView.as_view(), name="list"),

    path("invoices/", views.InvoiceListView.as_view(), name="invoice_list"),
    path("invoices/create/", views.InvoiceCreateView.as_view(), name="invoice_create"),
    path("invoices/<uuid:pk>/", views.InvoiceDetailView.as_view(), name="invoice_detail"),
    path("invoices/<uuid:pk>/edit/", views.InvoiceUpdateView.as_view(), name="invoice_edit"),
    path("invoices/<uuid:pk>/delete/", views.InvoiceDeleteView.as_view(), name="invoice_delete"),
    path("invoices/<uuid:pk>/approve/", views.InvoiceApproveView.as_view(), name="invoice_approve"),
    path("invoices/<uuid:pk>/pdf/", views.InvoicePDFView.as_view(), name="invoice_pdf"),
    path("invoices/<uuid:invoice_pk>/apply-discount/", views.DiscountApplyView.as_view(), name="invoice_apply_discount"),
    path("my-invoices/", StudentInvoiceListView.as_view(), name="student_invoice_list"),

    path("payments/", views.PaymentListView.as_view(), name="payment_list"),
    path("payments/create/", views.PaymentCreateView.as_view(), name="payment_create"),
    path("payments/<uuid:pk>/", views.PaymentDetailView.as_view(), name="payment_detail"),
    path("payments/<uuid:pk>/edit/", views.PaymentUpdateView.as_view(), name="payment_edit"),
    path("payments/<uuid:pk>/delete/", views.PaymentDeleteView.as_view(), name="payment_delete"),
    path("payments/<uuid:pk>/approve/", views.PaymentApproveView.as_view(), name="payment_approve"),

    path("fee-structures/", views.FeeStructureListView.as_view(), name="fee_list"),
    path("fee-structures/create/", views.FeeStructureCreateView.as_view(), name="fee_create"),
    path("fee-structures/<uuid:pk>/edit/", views.FeeStructureUpdateView.as_view(), name="fee_edit"),

    path("discounts/", views.DiscountListView.as_view(), name="discount_list"),
    path("discounts/create/", views.DiscountCreateView.as_view(), name="discount_create"),
    path("discounts/<uuid:pk>/", views.DiscountDetailView.as_view(), name="discount_detail"),
    path("discounts/<uuid:pk>/edit/", views.DiscountUpdateView.as_view(), name="discount_edit"),
    path("discounts/<uuid:pk>/delete/", views.DiscountDeleteView.as_view(), name="discount_delete"),
    path("discounts/apply/", views.DiscountApplyView.as_view(), name="discount_apply"),

    path("penalties/", views.PenaltyListView.as_view(), name="penalty_list"),
    path("penalties/create/", views.PenaltyCreateView.as_view(), name="penalty_create"),
    path("penalties/<uuid:pk>/", views.PenaltyDetailView.as_view(), name="penalty_detail"),
    path("penalties/<uuid:pk>/edit/", views.PenaltyUpdateView.as_view(), name="penalty_edit"),
    path("penalties/<uuid:pk>/delete/", views.PenaltyDeleteView.as_view(), name="penalty_delete"),

    path("approval-requests/", views.ApprovalRequestListView.as_view(), name="approval_request_list"),
    path("approval-requests/create/", views.ApprovalRequestCreateView.as_view(), name="approval_request_create"),
    path("approval-requests/<uuid:pk>/", views.ApprovalRequestDetailView.as_view(), name="approval_request_detail"),
    path("approval-requests/<uuid:pk>/approve/", views.ApprovalRequestApproveView.as_view(), name="approval_request_approve"),
    path("approval-requests/<uuid:pk>/reject/", views.ApprovalRequestRejectView.as_view(), name="approval_request_reject"),
    path("approval-requests/<uuid:pk>/cancel/", views.ApprovalRequestCancelView.as_view(), name="approval_request_cancel"),
]
