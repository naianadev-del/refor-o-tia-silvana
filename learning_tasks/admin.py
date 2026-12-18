

from django.contrib import admin
from .models import (
    LearningActivity,
    ActivityProgress,
    GuardianActivitySubmission,
    Assessment,
    AssessmentResult,
)


@admin.register(LearningActivity)
class LearningActivityAdmin(admin.ModelAdmin):
    list_display = ("title", "teacher", "subject", "due_date", "is_shared")
    list_filter = ("is_shared", "subject", "due_date")
    search_fields = ("title", "description", "teacher__user__email")
    filter_horizontal = ("classrooms", "learners")
    autocomplete_fields = ("teacher", "subject")


@admin.register(ActivityProgress)
class ActivityProgressAdmin(admin.ModelAdmin):
    list_display = ("activity", "learner", "status", "updated_at")
    list_filter = ("status", "updated_at")
    search_fields = ("activity__title", "learner__name")
    autocomplete_fields = ("activity", "learner")


@admin.register(GuardianActivitySubmission)
class GuardianActivitySubmissionAdmin(admin.ModelAdmin):
    list_display = ("title", "learner", "guardian", "activity_date", "submitted_at")
    list_filter = ("activity_date", "submitted_at")
    search_fields = ("title", "learner__name", "guardian__name")
    autocomplete_fields = ("guardian", "learner")
    readonly_fields = ("submitted_at",)


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "teacher",
        "subject",
        "classroom",
        "assessment_date",
    )
    list_filter = ("subject", "assessment_date")
    search_fields = ("title", "description")
    filter_horizontal = ("learners",)
    autocomplete_fields = ("teacher", "subject", "classroom")


@admin.register(AssessmentResult)
class AssessmentResultAdmin(admin.ModelAdmin):
    list_display = ("assessment", "learner", "score", "recorded_at")
    search_fields = ("assessment__title", "learner__name")
    autocomplete_fields = ("assessment", "learner", "recorded_by")

