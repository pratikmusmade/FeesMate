from django.contrib import messages
from home.mixins import StudentManageMixin, StudentViewMixin
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, UpdateView, DetailView, DeleteView

from .forms import StudentForm, StudentSearchForm
from .models import Student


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

    def form_valid(self, form):
        messages.success(self.request, "Student created successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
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