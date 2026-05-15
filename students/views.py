from django.contrib import messages
from home.mixins import StudentManageMixin, StudentViewMixin
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, UpdateView, DetailView, DeleteView

from .forms import StudentForm, StudentSearchForm
from .models import Student
from django.http import HttpResponseRedirect
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction


User = get_user_model()
class StudentListView(StudentViewMixin, ListView):
    model = Student
    template_name = "students/student_list.html"
    context_object_name = "students"
    paginate_by = 20

    def get_queryset(self):
        queryset = Student.objects.all().order_by("roll_no")
        self.search_form = StudentSearchForm(self.request.GET or None)

        if self.search_form.is_valid():
            search_query = self.search_form.cleaned_data.get("search_query")
            status = self.search_form.cleaned_data.get("status")
            grade = self.search_form.cleaned_data.get("grade")

            if search_query:
                queryset = queryset.filter(
                    Q(roll_no__icontains=search_query)
                    | Q(full_name__icontains=search_query)
                    | Q(email__icontains=search_query)
                )

            if status:
                queryset = queryset.filter(status=status)

            if grade:
                queryset = queryset.filter(grade__icontains=grade)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = getattr(self, "search_form", StudentSearchForm())
        return context


class StudentCreateView(StudentManageMixin, CreateView):
    model = Student
    form_class = StudentForm
    template_name = "students/student_form.html"
    success_url = reverse_lazy("students:student_list")

    def _split_name(self, full_name):
        parts = full_name.strip().split()
        if not parts:
            return "", ""
        first_name = parts[0]
        last_name = " ".join(parts[1:]) if len(parts) > 1 else ""
        return first_name, last_name

    @transaction.atomic
    def form_valid(self, form):
        self.object = form.save(commit=False)
        self.object.save()

        email = form.cleaned_data["email"].strip().lower()
        password = form.cleaned_data["password"]
        full_name = form.cleaned_data["full_name"]
        first_name, last_name = self._split_name(full_name)

        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
        )

        student_group, _ = Group.objects.get_or_create(name="STUDENT")
        user.groups.add(student_group)

        # If Student has user field:
        self.object.user = user
        self.object.save(update_fields=["user"])

        messages.success(self.request, "Student and login account created successfully.")
        return HttpResponseRedirect(self.get_success_url())

    def form_invalid(self, form):
        print("FORM ERRORS:", form.errors)
        print("NON FIELD ERRORS:", form.non_field_errors())
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class StudentUpdateView(StudentManageMixin, UpdateView):
    model = Student
    form_class = StudentForm
    template_name = "students/student_form.html"
    success_url = reverse_lazy("students:student_list")

    def form_valid(self, form):
        messages.success(self.request, "Student updated successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class StudentDetailView(StudentViewMixin, DetailView):
    model = Student
    template_name = "students/student_detail.html"
    context_object_name = "student"


class StudentDeleteView(StudentManageMixin, DeleteView):
    model = Student
    template_name = "students/student_confirm_delete.html"
    success_url = reverse_lazy("students:student_list")

    def form_valid(self, form):
        messages.success(self.request, "Student deleted successfully.")
        return super().form_valid(form)