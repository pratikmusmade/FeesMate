from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group, User

from home.mixins import FEE_MATE_ROLES


class CustomUserCreationForm(UserCreationForm):
    """Enhanced user creation form with additional fields."""

    first_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    last_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={"class": "form-control"}),
    )

    groups = forms.ModelChoiceField(
        queryset=Group.objects.none(),
        required=True,
        widget=forms.Select(attrs={"class": "form-control"}),
        help_text="Select user role",
        label="Role",
    )

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "password1", "password2", "groups")
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["groups"].queryset = Group.objects.filter(name__in=FEE_MATE_ROLES).order_by("name")

    def save(self, commit=True):
        user = super().save(commit=False)
        group = self.cleaned_data["groups"]

        if commit:
            user.save()
            user.groups.set([group])

        return user


class UserUpdateForm(forms.ModelForm):
    groups = forms.ModelChoiceField(
        queryset=Group.objects.none(),
        required=True,
        widget=forms.Select(attrs={"class": "form-control"}),
        help_text="Select user role",
        label="Role",
    )

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "is_active", "groups")
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-control"}),
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["groups"].queryset = Group.objects.filter(name__in=FEE_MATE_ROLES).order_by("name")

        if self.instance and self.instance.pk:
            current_group = self.instance.groups.first()
            if current_group:
                self.fields["groups"].initial = current_group.pk

    def save(self, commit=True):
        user = super().save(commit=False)
        selected_group = self.cleaned_data["groups"]

        if commit:
            user.save()
            user.groups.clear()
            user.groups.add(selected_group)

        return user


class GroupForm(forms.ModelForm):
    """Form for creating and updating groups."""

    class Meta:
        model = Group
        fields = ("name",)
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter group name (e.g., ADMIN, PRINCIPAL, ACCOUNTANT, CASHIER)",
                }
            ),
        }
        help_texts = {
            "name": "Group names should be uppercase (ADMIN, PRINCIPAL, ACCOUNTANT, CASHIER, STUDENT)"
        }


class ProfileUpdateForm(forms.ModelForm):
    """Form for users to update their own profile."""

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
        }
