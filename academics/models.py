import uuid
from django.db import models
from django.urls import reverse


class Course(models.Model):
    """Course/Program model."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    course_code = models.CharField(max_length=50, unique=True, help_text="Unique course code (e.g., CS101)")
    name = models.CharField(max_length=200)
    academic_year = models.CharField(max_length=20, help_text="e.g., 2026-2027")
    
    # Course Details
    description = models.TextField(blank=True, null=True)
    credits = models.PositiveIntegerField(default=1, help_text="Course credit hours")
    duration_weeks = models.PositiveIntegerField(blank=True, null=True, help_text="Course duration in weeks")
    
    # Status
    status = models.CharField(
        max_length=20,
        choices=[
            ('ACTIVE', 'Active'),
            ('INACTIVE', 'Inactive'),
            ('COMPLETED', 'Completed'),
            ('CANCELLED', 'Cancelled'),
        ],
        default='ACTIVE'
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['course_code']
        indexes = [
            models.Index(fields=['course_code']),
            models.Index(fields=['academic_year']),
            models.Index(fields=['status']),
        ]
        unique_together = ['course_code', 'academic_year']
    
    def __str__(self):
        return f"{self.course_code} - {self.name}"
    
    def get_absolute_url(self):
        return reverse('academics:course_detail', kwargs={'pk': self.pk})
    
    @property
    def is_active(self):
        return self.status == 'ACTIVE'


class Enrollment(models.Model):
    """Student enrollment in courses."""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(
        'students.Student',
        on_delete=models.CASCADE,
        related_name='enrollments'
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='enrollments'
    )
    
    # Enrollment Details
    enrolled_on = models.DateField()
    semester = models.CharField(max_length=50, help_text="e.g., Fall 2026, Spring 2027")
    
    # Status
    status = models.CharField(
        max_length=20,
        choices=[
            ('ENROLLED', 'Enrolled'),
            ('COMPLETED', 'Completed'),
            ('DROPPED', 'Dropped'),
            ('SUSPENDED', 'Suspended'),
            ('TRANSFERRED', 'Transferred'),
        ],
        default='ENROLLED'
    )
    
    # Financial
    enrollment_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        help_text="One-time enrollment fee"
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-enrolled_on']
        indexes = [
            models.Index(fields=['student', 'course']),
            models.Index(fields=['status']),
            models.Index(fields=['enrolled_on']),
        ]
        unique_together = ['student', 'course', 'semester']  # Student can only enroll once per course ans semester
    
    def __str__(self):
        return f"{self.student.roll_no} -> {self.course.course_code}"
    
    def get_absolute_url(self):
        return reverse('academics:enrollment_detail', kwargs={'pk': self.pk})
    
    @property
    def is_active(self):
        return self.status == 'ENROLLED'
