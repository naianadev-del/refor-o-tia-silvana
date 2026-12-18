from django.contrib import admin
from .models import PedagogicalReport, ReportHistory


class ReportHistoryInline(admin.TabularInline):
    model = ReportHistory
    extra = 0
    can_delete = False
    readonly_fields = (
        "previous_status",
        "new_status",
        "comment",
        "changed_by",
        "changed_at",
    )
    fields = readonly_fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(PedagogicalReport)
class PedagogicalReportAdmin(admin.ModelAdmin):
    list_display = (
        "learner",
        "teacher",
        "subject",
        "period",
        "start_date",
        "end_date",
        "status",
        "created_at",
    )
    list_filter = (
        "status",
        "period",
        "subject",
        "start_date",
    )
    search_fields = (
        "learner__name",
        "teacher__user__email",
        "subject__name",
        "observed_progress",
    )
    autocomplete_fields = (
        "learner",
        "teacher",
        "subject",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
        "sent_at",
    )
    inlines = [ReportHistoryInline]


@admin.register(ReportHistory)
class ReportHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "report",
        "previous_status",
        "new_status",
        "changed_by",
        "changed_at",
    )
    list_filter = ("new_status", "changed_at")
    search_fields = (
        "report__learner__name",
        "comment",
    )
    autocomplete_fields = ("report", "changed_by")
    readonly_fields = (
        "report",
        "previous_status",
        "new_status",
        "comment",
        "changed_by",
        "changed_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
