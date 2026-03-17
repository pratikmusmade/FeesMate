from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    # Dashboard
    path('', views.ReportDashboardView.as_view(), name='dashboard'),
    
    # Collection reports
    path('collections/', views.CollectionReportView.as_view(), name='collections'),
    path('collections/export/', views.CollectionExportView.as_view(), name='collections_export'),
    
    # Outstanding reports
    path('outstanding/', views.OutstandingReportView.as_view(), name='outstanding'),
    path('outstanding/export/', views.OutstandingExportView.as_view(), name='outstanding_export'),
    
    # Fee analysis
    path('fee-analysis/', views.FeeAnalysisReportView.as_view(), name='fee_analysis'),
    path('student-summary/', views.StudentSummaryReportView.as_view(), name='student_summary'),
    
    # Discount and penalty reports
    path('discounts/', views.DiscountReportView.as_view(), name='discounts'),
    path('penalties/', views.PenaltyReportView.as_view(), name='penalties'),
    
    # Financial summary
    path('financial-summary/', views.FinancialSummaryView.as_view(), name='financial_summary'),
    path('monthly-report/', views.MonthlyReportView.as_view(), name='monthly_report'),
]