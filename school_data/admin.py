from django.contrib import admin
from .models import (
    Classroom,
    ClassroomSubject,
    Collaborator,
    Enrollment,
    School,
    Subject,
)


class ClassroomSubjectInline(admin.TabularInline):
    model = ClassroomSubject
    extra = 1
    filter_horizontal = ("teachers",)


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(Collaborator)
class CollaboratorAdmin(admin.ModelAdmin):
    list_display = ("name", "job_title", "phone", "email", "status")
    list_filter = ("status", "job_title")
    search_fields = ("name", "job_title", "phone", "email")


@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ("name", "school", "grade", "school_year", "shift", "capacity", "is_active")
    list_filter = ("school", "school_year", "shift", "is_active")
    search_fields = ("name", "grade")
    inlines = [ClassroomSubjectInline]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("learner", "classroom", "enrollment_date", "status")
    list_filter = ("status", "classroom")
    search_fields = ("learner__name", "learner__code", "classroom__name")
    autocomplete_fields = ("learner", "classroom")


@admin.register(ClassroomSubject)
class ClassroomSubjectAdmin(admin.ModelAdmin):
    list_display = ("classroom", "subject")
    list_filter = ("subject", "classroom")
    search_fields = ("classroom__name", "subject__name")
    filter_horizontal = ("teachers",)
