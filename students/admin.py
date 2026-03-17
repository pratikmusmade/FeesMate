from django.contrib import admin
from .models import Student


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['roll_no', 'full_name', 'grade', 'semester', 'status', 'admission_date', 'created_at']
    list_filter = ['status', 'grade', 'semester', 'admission_date', 'created_at']
    search_fields = ['roll_no', 'full_name', 'email', 'phone']
    ordering = ['roll_no'] 
    readonly_fields = ['id', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('roll_no', 'full_name', 'grade', 'semester', 'section', 'status')
        }),
        ('Contact Information', {
            'fields': ('email', 'phone', 'address', 'emergency_contact')
        }),
        ('Personal Information', {
            'fields': ('date_of_birth', 'gender')
        }),
        ('Academic Information', {
            'fields': ('admission_date',)
        }),
        ('System Information', {
            'fields': ('id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related()
