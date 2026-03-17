from django import forms
from django.core.exceptions import ValidationError
from .models import Course, Enrollment
from students.models import Student


class CourseForm(forms.ModelForm):
    """Form for creating and editing courses."""
    
    class Meta:
        model = Course
        fields = [
            'course_code', 'name', 'academic_year', 'description', 
            'credits', 'duration_weeks', 'status'
        ]
        widgets = {
            'course_code': forms.TextInput(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'academic_year': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'credits': forms.NumberInput(attrs={'class': 'form-control'}),
            'duration_weeks': forms.NumberInput(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }
        help_texts = {
            'course_code': 'Unique course code (e.g., CS101, MATH201)',
            'academic_year': 'e.g., 2026-2027',
            'credits': 'Course credit hours',
            'duration_weeks': 'Course duration in weeks',
        }
    
    def clean(self):
        cleaned_data = super().clean()
        course_code = cleaned_data.get('course_code')
        academic_year = cleaned_data.get('academic_year')
        
        if course_code and academic_year:
            # Check if course_code + academic_year combination already exists
            queryset = Course.objects.filter(
                course_code=course_code,
                academic_year=academic_year
            )
            if self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)
            
            if queryset.exists():
                raise ValidationError(
                    f"Course {course_code} already exists for academic year {academic_year}"
                )
        
        return cleaned_data


class EnrollmentForm(forms.ModelForm):
    """Form for student enrollments."""
    
    class Meta:
        model = Enrollment
        fields = [
            'student', 'course', 'enrolled_on', 'semester', 
            'status', 'enrollment_fee'
        ]
        widgets = {
            'student': forms.Select(attrs={'class': 'form-control'}),
            'course': forms.Select(attrs={'class': 'form-control'}),
            'enrolled_on': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'semester': forms.TextInput(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'enrollment_fee': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }
        help_texts = {
            'semester': 'e.g., Fall 2026, Spring 2027',
            'enrollment_fee': 'One-time enrollment fee (optional)',
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show active students and courses
        self.fields['student'].queryset = Student.objects.filter(status='ACTIVE').order_by('roll_no')
        self.fields['course'].queryset = Course.objects.filter(status='ACTIVE').order_by('course_code')
    
    def clean(self):
        cleaned_data = super().clean()
        student = cleaned_data.get('student')
        course = cleaned_data.get('course')
        
        if student and course:
            # Check if student is already enrolled in this course
            queryset = Enrollment.objects.filter(student=student, course=course)
            if self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)
            
            if queryset.exists():
                raise ValidationError(
                    f"Student {student.roll_no} is already enrolled in course {course.course_code}"
                )
            
            # Check if student is active
            if student.status != 'ACTIVE':
                raise ValidationError("Only active students can be enrolled")
            
            # Check if course is active
            if course.status != 'ACTIVE':
                raise ValidationError("Only active courses are available for enrollment")
        
        return cleaned_data


class CourseSearchForm(forms.Form):
    """Form for searching courses."""
    
    search_query = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search by course code or name...'
        })
    )
    academic_year = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Filter by academic year...'
        })
    )
    status = forms.ChoiceField(
        choices=[('', 'All')] + Course._meta.get_field('status').choices,
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )


class EnrollmentSearchForm(forms.Form):
    """Form for searching enrollments."""
    
    search_query = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search by student roll no or course code...'
        })
    )
    status = forms.ChoiceField(
        choices=[('', 'All')] + Enrollment._meta.get_field('status').choices,
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    semester = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Filter by semester...'
        })
    )