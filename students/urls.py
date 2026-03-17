from django.urls import path
from . import views

app_name = "students"

urlpatterns = [
    path("", views.StudentListView.as_view(), name="student_list"),
    path("create/", views.StudentCreateView.as_view(), name="student_create"),
    path("<uuid:pk>/", views.StudentDetailView.as_view(), name="detail"),
    path("<uuid:pk>/edit/", views.StudentUpdateView.as_view(), name="student_edit"),
    path("<uuid:pk>/delete/", views.StudentDeleteView.as_view(), name="student_delete"),
]