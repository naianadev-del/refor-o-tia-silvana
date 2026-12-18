from django.urls import path
from . import views

app_name = "pedagogical_reports"

urlpatterns = [
    path("", views.report_list, name="report_list"),
    path("<int:report_id>/", views.report_detail, name="report_detail"),
    path(
        "<int:report_id>/status/",
        views.update_report_status,
        name="update_report_status",
    ),
]
