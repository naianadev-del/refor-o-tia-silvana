from django.contrib import admin
from .models import (
    Guardian,
    Learner,
    LearnerGuardian,
    StudentCodeHistory,
)


class LearnerGuardianInline(admin.TabularInline):
    model = LearnerGuardian
    extra = 1
    autocomplete_fields = ["guardian"]


@admin.register(Learner)
class LearnerAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "level", "grade", "status")
    list_filter = ("level", "status", "classroom", "school")
    search_fields = ("code", "name")
    filter_horizontal = ("teachers", "support_needs")
    inlines = [LearnerGuardianInline]
    readonly_fields = ("created_at", "updated_at")

    def get_list_filter(self, request):
        list_filter = super().get_list_filter(request)
        if request.user.is_superuser:
            return (*list_filter, "support_needs")
        return list_filter


class GuardianLearnerInline(admin.TabularInline):
    model = LearnerGuardian
    extra = 1
    autocomplete_fields = ["learner"]


@admin.register(Guardian)
class GuardianAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "email")
    search_fields = ("name", "phone", "email")
    autocomplete_fields = ["user"]
    inlines = [GuardianLearnerInline]
    readonly_fields = ("created_at",)


@admin.register(StudentCodeHistory)
class StudentCodeHistoryAdmin(admin.ModelAdmin):
    list_display = ("learner", "previous_code", "new_code", "changed_at", "changed_by")
    search_fields = ("learner__name", "previous_code", "new_code")
    readonly_fields = (
        "learner",
        "previous_code",
        "new_code",
        "changed_at",
        "changed_by",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
