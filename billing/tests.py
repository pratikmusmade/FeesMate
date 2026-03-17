from django.test import TestCase

# Create your tests here.
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User, Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from academics.models import Course, Enrollment
from students.models import Student
from .models import Invoice, Discount, PaymentApprovalRequest, InvoiceLine
from .services import BillingService, ApprovalService


class BillingBaseTestCase(TestCase):
    def setUp(self):
        for group_name in ["ADMIN", "ACCOUNTANT", "PRINCIPAL"]:
            Group.objects.get_or_create(name=group_name)

        self.admin = User.objects.create_user(username="admin", password="pass123")
        self.admin.groups.add(Group.objects.get(name="ADMIN"))

        self.principal = User.objects.create_user(username="principal", password="pass123")
        self.principal.groups.add(Group.objects.get(name="PRINCIPAL"))

        self.student = Student.objects.create(
            roll_no="STU001",
            full_name="Test Student",
            email="student@example.com",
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
            invoice_no="INV-001",
            enrollment=self.enrollment,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=30),
            min_pay_without_approval=Decimal("100.00"),
            currency="USD",
            status="DRAFT",
        )
        BillingService.add_invoice_line(
            invoice=self.invoice,
            description="Tuition",
            amount=Decimal("1000.00"),
            quantity=1,
            line_type="FEE",
            is_manual=True,
            created_by=self.admin,
        )

    def login(self, user):
        self.client.force_login(user)


class BillingServiceTests(BillingBaseTestCase):
    @patch("notifications.services.NotificationService.queue_notification")
    def test_issue_invoice(self, mock_queue):
        BillingService.issue_invoice(self.invoice, self.admin)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, "ISSUED")

    def test_apply_discount_creates_invoice_discount(self):
        discount = Discount.objects.create(
            name="Merit",
            discount_type="PERCENT",
            value=Decimal("10.00"),
            requires_approval=False,
            valid_from=date.today() - timedelta(days=1),
            valid_until=date.today() + timedelta(days=5),
            is_active=True,
        )
        BillingService.apply_discount(self.invoice, discount.id, self.admin)
        self.invoice.refresh_from_db()
        self.assertTrue(self.invoice.applied_discounts.filter(discount=discount).exists())

    @patch("notifications.services.NotificationService.queue_notification")
    def test_create_and_approve_request(self, mock_queue):
        self.invoice.status = "ISSUED"
        self.invoice.save(update_fields=["status"])

        request_obj = ApprovalService.create_approval_request(
            invoice=self.invoice,
            student=self.student,
            requested_amount=Decimal("50.00"),
            reason="Need partial payment approval",
            valid_hours=24,
        )
        self.assertEqual(request_obj.status, "PENDING")

        ApprovalService.approve_request(
            approval_request=request_obj,
            principal_user=self.principal,
            approved_amount=Decimal("50.00"),
            comment="Approved",
        )
        request_obj.refresh_from_db()
        self.assertEqual(request_obj.status, "APPROVED")


class BillingViewTests(BillingBaseTestCase):
    def test_discount_list_page_loads(self):
        self.login(self.admin)
        response = self.client.get(reverse("billing:discount_list"))
        self.assertEqual(response.status_code, 200)

    @patch("notifications.services.NotificationService.queue_notification")
    def test_create_approval_request_view(self, mock_queue):
        self.login(self.admin)
        self.invoice.status = "ISSUED"
        self.invoice.save(update_fields=["status"])

        response = self.client.post(
            reverse("billing:approval_request_create"),
            {
                "invoice": self.invoice.id,
                "requested_amount": "50.00",
                "reason": "Need approval",
                "valid_hours": 24,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(PaymentApprovalRequest.objects.count(), 1)

    def test_penalty_update_view_loads(self):
        penalty = InvoiceLine.objects.create(
            invoice=self.invoice,
            description="Penalty: Late fee",
            amount=Decimal("25.00"),
            quantity=1,
            line_type="PENALTY",
            is_manual=True,
            created_by=self.admin,
        )
        self.login(self.admin)
        response = self.client.get(reverse("billing:penalty_edit", kwargs={"pk": penalty.pk}))
        self.assertEqual(response.status_code, 200)
