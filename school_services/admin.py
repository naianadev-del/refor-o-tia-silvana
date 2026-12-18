from django.contrib import admin
from .models import StudentProgress, FinancialEntry, ScheduleEvent, SchoolNotice, StudentDocument, ParticipationCertificate

@admin.register(StudentProgress)
class StudentProgressAdmin(admin.ModelAdmin):
    list_display = ("learner", "recorded_on", "teacher", "visible_to_guardian")
    list_filter = ("recorded_on", "visible_to_guardian")
    search_fields = ("learner__name", "learner__code", "teacher__user__email", "difficulties", "achievements")
    autocomplete_fields = ("learner", "teacher")

@admin.register(FinancialEntry)
class FinancialEntryAdmin(admin.ModelAdmin):
    list_display = ("learner", "description", "amount", "due_date", "status", "kind")
    list_filter = ("status", "kind", "due_date")
    search_fields = ("learner__name", "description")
    autocomplete_fields = ("learner",)

@admin.register(ScheduleEvent)
class ScheduleEventAdmin(admin.ModelAdmin):
    list_display = ("title", "starts_at", "ends_at", "classroom", "learner", "location")
    list_filter = ("starts_at", "classroom")
    search_fields = ("title", "description", "learner__name", "classroom__name")
    autocomplete_fields = ("classroom", "learner")

@admin.register(SchoolNotice)
class SchoolNoticeAdmin(admin.ModelAdmin):
    list_display = ("title", "published_at", "visible_to_guardians", "active")
    list_filter = ("active", "visible_to_guardians", "published_at")
    search_fields = ("title", "message")

@admin.register(StudentDocument)
class StudentDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "learner", "uploaded_at", "visible_to_guardian")
    list_filter = ("visible_to_guardian", "uploaded_at")
    search_fields = ("title", "learner__name")
    autocomplete_fields = ("learner",)

@admin.register(ParticipationCertificate)
class ParticipationCertificateAdmin(admin.ModelAdmin):
    list_display = ("title", "learner", "issued_on")
    list_filter = ("issued_on",)
    search_fields = ("title", "learner__name")
    autocomplete_fields = ("learner",)
