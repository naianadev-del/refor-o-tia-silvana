from django.contrib import admin
from .models import TeacherProfile


@admin.register(TeacherProfile)
class TeacherProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "phone",
        "hire_date",
        "status",
    )

    list_filter = ("status",)
    search_fields = (
        "user__email",
        "user__first_name",
        "user__last_name",
        "phone",
    )

    ordering = ("user__first_name",)
    readonly_fields = ("created_at", "updated_at")

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if request.user.is_superuser:
            return fieldsets

        return tuple(
            (
                title,
                {
                    **options,
                    "fields": tuple(
                        field
                        for field in options["fields"]
                        if field != "remuneration"
                    ),
                },
            )
            for title, options in fieldsets
        )
