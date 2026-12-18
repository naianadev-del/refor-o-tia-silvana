from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from user_accounts.admin_forms import AdminUserCreationForm
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    model = User
    add_form = AdminUserCreationForm
    privileged_fields = frozenset(
        {"is_staff", "is_superuser", "groups", "user_permissions"}
    )

    list_display = (
        "email",
        "first_name",
        "last_name",
        "role",
        "is_active",
        "is_staff",
        "is_superuser",
    )

    list_filter = ("role", "is_active", "is_staff", "is_superuser")
    search_fields = ("email", "first_name", "last_name")
    ordering = ("email",)

    fieldsets = (
        ("Acesso", {"fields": ("email", "password")}),
        ("Informações pessoais", {"fields": ("first_name", "last_name", "photo")}),
        ("Perfil e permissões", {
            "fields": (
                "role",
                "is_active",
                "is_staff",
                "is_superuser",
                "groups",
                "user_permissions",
            )
        }),
        ("Datas", {"fields": ("last_login", "date_joined")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": (
                "email",
                "first_name",
                "last_name",
                "photo",
                "role",
                "password1",
                "password2",
                "is_superuser",
                "is_staff",
                "is_active",
            ),
        }),
    )

    readonly_fields = ("last_login", "date_joined")
    filter_horizontal = ("groups", "user_permissions")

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
                        if field not in self.privileged_fields
                    ),
                },
            )
            for title, options in fieldsets
        )

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if not request.user.is_superuser:
            queryset = queryset.filter(is_staff=False, is_superuser=False)
        return queryset

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser:
            obj.is_staff = False
            obj.is_superuser = False
        super().save_model(request, obj, form, change)
