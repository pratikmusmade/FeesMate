import uuid
from django.db import models
from django.urls import reverse
from django.conf import settings


class Student(models.Model):
    """Student master profile model."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    roll_no = models.CharField(max_length=50, unique=True, help_text="Unique student roll number")
    full_name = models.CharField(max_length=200)
    grade = models.CharField(max_length=50, blank=True, help_text="Grade or class")
    semester = models.CharField(max_length=50, blank=True, help_text="Current semester")
    section = models.CharField(max_length=20, blank=True, null=True, help_text="Class section")
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="student_profile",
    )
    
    # Contact Information
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    
    # Personal Information
    date_of_birth = models.DateField(blank=True, null=True)
    gender = models.CharField(
        max_length=1,
        choices=[('M', 'Male'), ('F', 'Female'), ('O', 'Other')],
        blank=True,
        null=True
    )
    emergency_contact = models.CharField(max_length=200, blank=True, null=True)
    
    # Academic Information
    admission_date = models.DateField(blank=True, null=True)
    
    # Status
    status = models.CharField(
        max_length=20,
        choices=[
            ('ACTIVE', 'Active'),
            ('INACTIVE', 'Inactive'),
            ('GRADUATED', 'Graduated'),
            ('TRANSFERRED', 'Transferred'),
            ('SUSPENDED', 'Suspended'),
        ],
        default='ACTIVE'
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['roll_no']
        indexes = [
            models.Index(fields=['roll_no']),
            models.Index(fields=['status']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"{self.roll_no} - {self.full_name}"
    
    def get_absolute_url(self):
        return reverse('students:detail', kwargs={'pk': self.pk})
    
    @property
    def is_active(self):
        return self.status == 'ACTIVE'
