from django.contrib import admin

from academics.models import AttendanceRecord


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = (
        "attendance_date",
        "classroom",
        "learner",
        "status",
        "recorded_by",
    )
    list_filter = ("attendance_date", "classroom", "status")
    search_fields = ("learner__name", "classroom__name")
    autocomplete_fields = ("classroom", "learner", "recorded_by")
    date_hierarchy = "attendance_date"
