from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from academics.models import Course, Enrollment
from billing.models import Invoice, Payment
from students.models import Student
from .models import NotificationTemplate, NotificationLog
from .services import NotificationService


class NotificationBaseTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="admin", password="pass123")
        self.student = Student.objects.create(
            roll_no="STU001",
            full_name="Test Student",
            email="student@example.com",
            status="ACTIVE",
        )
        self.course = Course.objects.create(
            course_code="CS101",
            name="Computer Science",
            academic_year="2026-2027",
        )
        self.enrollment = Enrollment.objects.create(
            student=self.student,
            course=self.course,
            enrolled_on=date.today(),
            semester="Fall 2026",
        )
        self.invoice = Invoice.objects.create(
            invoice_no="INV-100",
            enrollment=self.enrollment,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=10),
            total_amount=Decimal("1000.00"),
            paid_amount=Decimal("0.00"),
            outstanding_amount=Decimal("1000.00"),
            currency="USD",
            status="ISSUED",
        )
        self.payment = Payment.objects.create(
            invoice=self.invoice,
            receipt_no="RCPT-100",
            amount_paid=Decimal("250.00"),
            mode="CASH",
            status="APPROVED",
            collected_by=self.user,
            paid_at=date.today(),
        )
        self.template = NotificationTemplate.objects.create(
            event_type="INVOICE_ISSUED",
            channel="EMAIL",
            template_code="invoice_issued",
            name="Invoice Issued",
            subject_template="Invoice {invoice_number}",
            body_template="Dear {student_name}, amount due is {currency} {total_amount}.",
            is_active=True,
            send_immediately=True,
        )

    def login(self):
        self.client.force_login(self.user)


class NotificationServiceTests(NotificationBaseTestCase):
    @patch("notifications.services.send_mail")
    def test_queue_notification_creates_log(self, mock_send_mail):
        log = NotificationService.queue_notification(
            event_type="INVOICE_ISSUED",
            student=self.student,
            invoice=self.invoice,
            created_by=self.user,
        )
        self.assertIsNotNone(log)
        self.assertTrue(NotificationLog.objects.exists())

    @patch("notifications.services.send_mail")
    def test_send_custom_notification(self, mock_send_mail):
        log = NotificationService.send_custom_notification(
            student=self.student,
            subject="Hello",
            message="World",
            created_by=self.user,
        )
        log.refresh_from_db()
        self.assertEqual(log.status, "SENT")


class NotificationViewTests(NotificationBaseTestCase):
    def test_template_list_page_loads(self):
        self.login()
        response = self.client.get(reverse("notifications:template_list"))
        self.assertEqual(response.status_code, 200)

    @patch("notifications.services.send_mail")
    def test_send_invoice_notification_view(self, mock_send_mail):
        self.login()
        response = self.client.post(
            reverse("notifications:send_invoice", kwargs={"invoice_id": self.invoice.pk}),
            {"invoice": str(self.invoice.pk)},
        )
        self.assertEqual(response.status_code, 302)

    @patch("notifications.services.send_mail")
    def test_send_custom_notification_view(self, mock_send_mail):
        self.login()
        response = self.client.post(
            reverse("notifications:send"),
            {
                "student": str(self.student.pk),
                "subject": "Manual Notice",
                "message": "Please contact admin.",
            },
        )
        self.assertEqual(response.status_code, 302)
