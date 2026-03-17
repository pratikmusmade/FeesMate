from django import forms
from .models import Student


class StudentForm(forms.ModelForm):
    """Student registration and profile form."""
    
    class Meta:
        model = Student
        fields = [
            'roll_no', 'full_name', 'grade', 'semester', 'section',
            'email', 'phone', 'address', 'date_of_birth', 'gender',
            'emergency_contact', 'admission_date', 'status'
        ]
        widgets = {
            'roll_no': forms.TextInput(attrs={'class': 'form-control'}),
            'full_name': forms.TextInput(attrs={'class': 'form-control'}),
            'grade': forms.TextInput(attrs={'class': 'form-control'}),
            'semester': forms.TextInput(attrs={'class': 'form-control'}),
            'section': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'date_of_birth': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'gender': forms.Select(attrs={'class': 'form-control'}),
            'emergency_contact': forms.TextInput(attrs={'class': 'form-control'}),
            'admission_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }
        help_texts = {
            'roll_no': 'Unique student identification number',
            'emergency_contact': 'Emergency contact person and phone',
            'grade': 'Student grade or class',
            'semester': 'Current semester',
        }
    
    def clean_roll_no(self):
        roll_no = self.cleaned_data['roll_no']
        # Check if roll_no already exists (excluding current instance for updates)
        queryset = Student.objects.filter(roll_no=roll_no)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        
        if queryset.exists():
            raise forms.ValidationError("A student with this roll number already exists.")
        
        return roll_no


class StudentSearchForm(forms.Form):
    """Form for searching students."""
    
    search_query = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search by name, roll number, or email...'
        })
    )
    status = forms.ChoiceField(
        choices=[('', 'All')] + Student._meta.get_field('status').choices,
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    grade = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Filter by grade...'
        })
    )