from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import Group
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, TemplateView, UpdateView

from home.mixins import (
    AdminRequiredMixin,
    ROLE_ACCOUNTANT,
    ROLE_ADMIN,
    ROLE_CASHIER,
    ROLE_PRINCIPAL,
    ROLE_STUDENT,
)
from .forms import CustomUserCreationForm, GroupForm, ProfileUpdateForm, UserUpdateForm

User = get_user_model()


class ProfileView(LoginRequiredMixin, TemplateView):
    """User profile view."""

    template_name = "accounts/profile.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["user"] = self.request.user
        return context


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    """Allow logged-in user to update own profile."""

    model = User
    form_class = ProfileUpdateForm
    template_name = "accounts/profile_form.html"
    success_url = reverse_lazy("accounts:profile")

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, "Profile updated successfully.")
        return super().form_valid(form)


class UserListView(AdminRequiredMixin, ListView):
    """List all users."""

    model = User
    template_name = "accounts/user_list.html"
    context_object_name = "users"
    paginate_by = 20

    def get_queryset(self):
        return User.objects.prefetch_related("groups").order_by("username")


class UserCreateView(AdminRequiredMixin, CreateView):
    """Create new user."""

    model = User
    form_class = CustomUserCreationForm
    template_name = "accounts/user_form.html"
    success_url = reverse_lazy("accounts:user_list")

    def form_valid(self, form):
        messages.success(self.request, "User created successfully.")
        return super().form_valid(form)


class UserUpdateView(AdminRequiredMixin, UpdateView):
    """Update existing user."""

    model = User
    form_class = UserUpdateForm
    template_name = "accounts/user_form.html"
    success_url = reverse_lazy("accounts:user_list")

    def form_valid(self, form):
        messages.success(self.request, "User updated successfully.")
        return super().form_valid(form)


class UserDeleteView(AdminRequiredMixin, DeleteView):
    """Delete user."""

    model = User
    template_name = "accounts/user_confirm_delete.html"
    success_url = reverse_lazy("accounts:user_list")

    def form_valid(self, form):
        messages.success(self.request, "User deleted successfully.")
        return super().form_valid(form)


class GroupListView(AdminRequiredMixin, ListView):
    """List all groups."""

    model = Group
    template_name = "accounts/group_list.html"
    context_object_name = "groups"


class GroupCreateView(AdminRequiredMixin, CreateView):
    """Create new group."""

    model = Group
    form_class = GroupForm
    template_name = "accounts/group_form.html"
    success_url = reverse_lazy("accounts:group_list")

    def form_valid(self, form):
        messages.success(self.request, "Group created successfully.")
        return super().form_valid(form)


class GroupUpdateView(AdminRequiredMixin, UpdateView):
    """Update existing group."""

    model = Group
    form_class = GroupForm
    template_name = "accounts/group_form.html"
    success_url = reverse_lazy("accounts:group_list")

    def form_valid(self, form):
        messages.success(self.request, "Group updated successfully.")
        return super().form_valid(form)


@login_required
def dashboard_redirect(request):
    """Redirect to appropriate dashboard/module based on user role."""

    user = request.user

    if user.is_superuser or user.groups.filter(name=ROLE_ADMIN).exists():
        return redirect("home")

    if user.groups.filter(name=ROLE_PRINCIPAL).exists():
        return redirect("home")

    if user.groups.filter(name=ROLE_ACCOUNTANT).exists():
        return redirect("home")

    if user.groups.filter(name=ROLE_CASHIER).exists():
        return redirect("home")

    if user.groups.filter(name=ROLE_STUDENT).exists():
        return redirect("home")

    return redirect("home")