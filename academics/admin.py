from django.contrib import admin
from .models import Course, Enrollment


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['course_code', 'name', 'academic_year', 'credits', 'duration_weeks', 'status', 'created_at']
    list_filter = ['status', 'academic_year', 'credits', 'created_at']
    search_fields = ['course_code', 'name', 'description']
    ordering = ['course_code']
    readonly_fields = ['id', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Course Information', {
            'fields': ('course_code', 'name', 'academic_year', 'status')
        }),
        ('Course Details', {
            'fields': ('description', 'credits', 'duration_weeks')
        }),
        ('System Information', {
            'fields': ('id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ['student', 'course', 'enrolled_on', 'semester', 'status', 'enrollment_fee', 'created_at']
    list_filter = ['status', 'enrolled_on', 'semester', 'course__academic_year', 'created_at']
    search_fields = ['student__roll_no', 'student__full_name', 'course__course_code', 'course__name']
    ordering = ['-enrolled_on']
    readonly_fields = ['id', 'created_at', 'updated_at']
    autocomplete_fields = ['student', 'course']
    
    fieldsets = (
        ('Enrollment Information', {
            'fields': ('student', 'course', 'enrolled_on', 'semester', 'status')
        }),
        ('Financial Information', {
            'fields': ('enrollment_fee',)
        }),
        ('System Information', {
            'fields': ('id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('student', 'course')
