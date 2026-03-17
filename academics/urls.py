from django.urls import path
from . import views

app_name = "academics"

urlpatterns = [
    path("", views.CourseListView.as_view(), name="index"),

    path("courses/", views.CourseListView.as_view(), name="course_list"),
    path("courses/create/", views.CourseCreateView.as_view(), name="course_create"),
    path("courses/<uuid:pk>/", views.CourseDetailView.as_view(), name="course_detail"),
    path("courses/<uuid:pk>/edit/", views.CourseUpdateView.as_view(), name="course_edit"),
    path("courses/<uuid:pk>/delete/", views.CourseDeleteView.as_view(), name="course_delete"),

    path("enrollments/", views.EnrollmentListView.as_view(), name="enrollment_list"),
    path("enrollments/create/", views.EnrollmentCreateView.as_view(), name="enrollment_create"),
    path("enrollments/<uuid:pk>/", views.EnrollmentDetailView.as_view(), name="enrollment_detail"),
    path("enrollments/<uuid:pk>/edit/", views.EnrollmentUpdateView.as_view(), name="enrollment_edit"),
    path("enrollments/<uuid:pk>/delete/", views.EnrollmentDeleteView.as_view(), name="enrollment_delete"),
]