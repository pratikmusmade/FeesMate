from django.contrib import messages
from home.mixins import AcademicManageMixin, AcademicViewMixin
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, UpdateView, DetailView, DeleteView

from .forms import CourseForm, EnrollmentForm, CourseSearchForm, EnrollmentSearchForm
from .models import Course, Enrollment


class CourseListView(AcademicViewMixin, ListView):
    model = Course
    template_name = "academics/course_list.html"
    context_object_name = "courses"
    paginate_by = 20

    def get_queryset(self):
        queryset = Course.objects.all().order_by("course_code")
        self.search_form = CourseSearchForm(self.request.GET or None)

        if self.search_form.is_valid():
            search_query = self.search_form.cleaned_data.get("search_query")
            academic_year = self.search_form.cleaned_data.get("academic_year")
            status = self.search_form.cleaned_data.get("status")

            if search_query:
                queryset = queryset.filter(
                    Q(course_code__icontains=search_query)
                    | Q(name__icontains=search_query)
                )

            if academic_year:
                queryset = queryset.filter(academic_year__icontains=academic_year)

            if status:
                queryset = queryset.filter(status=status)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = getattr(self, "search_form", CourseSearchForm())
        context["total_courses"] = Course.objects.count()
        context["active_courses"] = Course.objects.filter(status="ACTIVE").count()
        context["total_enrollments"] = Enrollment.objects.count()
        return context


class CourseCreateView(AcademicManageMixin, CreateView):
    model = Course
    form_class = CourseForm
    template_name = "academics/course_form.html"
    success_url = reverse_lazy("academics:course_list")

    def form_valid(self, form):
        messages.success(self.request, "Course created successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class CourseUpdateView(AcademicManageMixin, UpdateView):
    model = Course
    form_class = CourseForm
    template_name = "academics/course_form.html"
    success_url = reverse_lazy("academics:course_list")

    def form_valid(self, form):
        messages.success(self.request, "Course updated successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class CourseDetailView(AcademicViewMixin, DetailView):
    model = Course
    template_name = "academics/course_detail.html"
    context_object_name = "course"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["enrollments"] = self.object.enrollments.select_related("student").order_by("-enrolled_on")
        return context


class CourseDeleteView(AcademicManageMixin, DeleteView):
    model = Course
    template_name = "academics/course_confirm_delete.html"
    success_url = reverse_lazy("academics:course_list")

    def form_valid(self, form):
        messages.success(self.request, "Course deleted successfully.")
        return super().form_valid(form)


class EnrollmentListView(AcademicViewMixin, ListView):
    model = Enrollment
    template_name = "academics/enrollment_list.html"
    context_object_name = "enrollments"
    paginate_by = 20

    def get_queryset(self):
        queryset = (
            Enrollment.objects.select_related("student", "course")
            .all()
            .order_by("-enrolled_on", "student__roll_no")
        )
        self.search_form = EnrollmentSearchForm(self.request.GET or None)

        if self.search_form.is_valid():
            search_query = self.search_form.cleaned_data.get("search_query")
            status = self.search_form.cleaned_data.get("status")
            semester = self.search_form.cleaned_data.get("semester")

            if search_query:
                queryset = queryset.filter(
                    Q(student__roll_no__icontains=search_query)
                    | Q(student__full_name__icontains=search_query)
                    | Q(course__course_code__icontains=search_query)
                    | Q(course__name__icontains=search_query)
                )

            if status:
                queryset = queryset.filter(status=status)

            if semester:
                queryset = queryset.filter(semester__icontains=semester)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = getattr(self, "search_form", EnrollmentSearchForm())
        context["total_enrollments"] = Enrollment.objects.count()
        context["active_enrollments"] = Enrollment.objects.filter(status="ENROLLED").count()
        context["completed_enrollments"] = Enrollment.objects.filter(status="COMPLETED").count()
        return context


class EnrollmentCreateView(AcademicManageMixin, CreateView):
    model = Enrollment
    form_class = EnrollmentForm
    template_name = "academics/enrollment_form.html"
    success_url = reverse_lazy("academics:enrollment_list")

    def form_valid(self, form):
        messages.success(self.request, "Enrollment created successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class EnrollmentUpdateView(AcademicManageMixin, UpdateView):
    model = Enrollment
    form_class = EnrollmentForm
    template_name = "academics/enrollment_form.html"
    success_url = reverse_lazy("academics:enrollment_list")

    def form_valid(self, form):
        messages.success(self.request, "Enrollment updated successfully.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return self.render_to_response(self.get_context_data(form=form))


class EnrollmentDetailView(AcademicViewMixin, DetailView):
    model = Enrollment
    template_name = "academics/enrollment_detail.html"
    context_object_name = "enrollment"


class EnrollmentDeleteView(AcademicManageMixin, DeleteView):
    model = Enrollment
    template_name = "academics/enrollment_confirm_delete.html"
    success_url = reverse_lazy("academics:enrollment_list")

    def form_valid(self, form):
        messages.success(self.request, "Enrollment deleted successfully.")
        return super().form_valid(form)