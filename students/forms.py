from django import forms
from .models import Student
from django.db import transaction
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

User = get_user_model()

class StudentForm(forms.ModelForm):
    """Student registration and profile form."""

    password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
        help_text="Set login password for the student.",
    )
    confirm_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
        label="Confirm password",
    )

    class Meta:
        model = Student
        fields = [
            "roll_no",
            "full_name",
            "grade",
            "semester",
            "section",
            "email",
            "phone",
            "address",
            "date_of_birth",
            "gender",
            "emergency_contact",
            "admission_date",
            "status",
        ]
        widgets = {
            "roll_no": forms.TextInput(attrs={"class": "form-control"}),
            "full_name": forms.TextInput(attrs={"class": "form-control"}),
            "grade": forms.TextInput(attrs={"class": "form-control"}),
            "semester": forms.TextInput(attrs={"class": "form-control"}),
            "section": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "address": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "date_of_birth": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "gender": forms.Select(attrs={"class": "form-control"}),
            "emergency_contact": forms.TextInput(attrs={"class": "form-control"}),
            "admission_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "status": forms.Select(attrs={"class": "form-control"}),
        }
        help_texts = {
            "roll_no": "Unique student identification number",
            "emergency_contact": "Emergency contact person and phone",
            "grade": "Student grade or class",
            "semester": "Current semester",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Password required only when creating a new student
        if not self.instance.pk:
            self.fields["password"].required = True
            self.fields["confirm_password"].required = True

    def clean_roll_no(self):
        roll_no = self.cleaned_data["roll_no"]
        queryset = Student.objects.filter(roll_no=roll_no)

        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)

        if queryset.exists():
            raise forms.ValidationError("A student with this roll number already exists.")

        return roll_no

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        # If username=email, prevent duplicate auth users
        queryset = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            # adjust this only if Student has linked user field in your model
            pass

        if not self.instance.pk and queryset.exists():
            raise forms.ValidationError("A user with this email already exists.")

        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")

        if not self.instance.pk:
            if not password:
                self.add_error("password", "Password is required.")
            if not confirm_password:
                self.add_error("confirm_password", "Confirm password is required.")

        if password or confirm_password:
            if password != confirm_password:
                self.add_error("confirm_password", "Passwords do not match.")

        return cleaned_data

    def _split_name(self, full_name):
        parts = full_name.strip().split()
        if not parts:
            return "", ""
        first_name = parts[0]
        last_name = " ".join(parts[1:]) if len(parts) > 1 else ""
        return first_name, last_name

    @transaction.atomic
    def save(self, commit=True):
        is_create = self.instance.pk is None
        student = super().save(commit=False)

        if not commit:
            return student

        student.save()

        email = self.cleaned_data["email"].strip().lower()
        full_name = self.cleaned_data["full_name"]
        password = self.cleaned_data.get("password")
        first_name, last_name = self._split_name(full_name)

        if is_create:
            if User.objects.filter(email__iexact=email).exists():
                raise forms.ValidationError({"email": "A user with this email already exists."})

            user = User.objects.create_user(
                username=email,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )

            student_group, _ = Group.objects.get_or_create(name="STUDENT")
            user.groups.add(student_group)

            # If Student model has user relation:
            student.user = user
            student.save(update_fields=["user"])

        return student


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