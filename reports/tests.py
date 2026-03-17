from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from academics.models import Course, Enrollment
from billing.models import Invoice, InvoiceLine, Payment
from students.models import Student


class ReportsViewTests(TestCase):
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
            invoice_no="INV-001",
            enrollment=self.enrollment,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=10),
            total_amount=Decimal("1000.00"),
            paid_amount=Decimal("300.00"),
            outstanding_amount=Decimal("700.00"),
            currency="USD",
            status="ISSUED",
        )
        InvoiceLine.objects.create(
            invoice=self.invoice,
            description="Tuition",
            amount=Decimal("1000.00"),
            quantity=1,
            line_type="FEE",
            is_manual=True,
            created_by=self.user,
        )
        InvoiceLine.objects.create(
            invoice=self.invoice,
            description="Penalty: Late fee",
            amount=Decimal("50.00"),
            quantity=1,
            line_type="PENALTY",
            is_manual=True,
            created_by=self.user,
        )
        Payment.objects.create(
            invoice=self.invoice,
            receipt_no="RCPT-001",
            amount_paid=Decimal("300.00"),
            mode="CASH",
            status="APPROVED",
            collected_by=self.user,
            paid_at=date.today(),
        )
        self.client.force_login(self.user)

    def test_dashboard_loads(self):
        response = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Reports Dashboard")

    def test_collections_report_loads(self):
        response = self.client.get(reverse("reports:collections"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Collections Report")

    def test_outstanding_export_returns_csv(self):
        response = self.client.get(reverse("reports:outstanding_export"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")

    def test_penalties_report_loads(self):
        response = self.client.get(reverse("reports:penalties"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Penalty Report")
