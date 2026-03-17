from django.urls import path
from . import views

app_name = "notifications"

urlpatterns = [
    path("", views.NotificationListView.as_view(), name="list"),

    path("templates/", views.EmailTemplateListView.as_view(), name="template_list"),
    path("templates/create/", views.EmailTemplateCreateView.as_view(), name="template_create"),
    path("templates/<uuid:pk>/", views.EmailTemplateDetailView.as_view(), name="template_detail"),
    path("templates/<uuid:pk>/edit/", views.EmailTemplateUpdateView.as_view(), name="template_edit"),
    path("templates/<uuid:pk>/delete/", views.EmailTemplateDeleteView.as_view(), name="template_delete"),
    path("logs/", views.NotificationLogListView.as_view(), name="log_list"),
    path("logs/<uuid:pk>/", views.NotificationLogDetailView.as_view(), name="log_detail"),

    path("send/", views.SendNotificationView.as_view(), name="send"),
    path("send/bulk/", views.BulkNotificationView.as_view(), name="send_bulk"),
    path("send/invoice/<uuid:invoice_id>/", views.SendInvoiceNotificationView.as_view(), name="send_invoice"),
    path("send/payment/<uuid:payment_id>/", views.SendPaymentNotificationView.as_view(), name="send_payment"),
]
