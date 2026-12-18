from django.core.exceptions import PermissionDenied

from educators.models import TeacherProfile
from pedagogical_reports.models import PedagogicalReport


def is_admin_user(user):
    return (
        user.is_authenticated
        and user.is_active
        and (
            user.is_superuser
            or user.role == "ADMIN"
        )
    )


def get_accessible_reports(user):
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied(
            "É necessário estar autenticado."
        )

    if is_admin_user(user):
        return PedagogicalReport.objects.all()

    if user.role == "TEACHER":
        profile = TeacherProfile.objects.filter(user=user).first()
        if profile is None:
            raise PermissionDenied(
                "Perfil de professor não encontrado."
            )

        if profile.status != "ACTIVE":
            raise PermissionDenied(
                "Seu perfil não está ativo."
            )

        return PedagogicalReport.objects.filter(
            teacher=profile
        )

    raise PermissionDenied(
        "Você não possui acesso aos relatórios."
    )


def can_access_report(user, report):
    return get_accessible_reports(user).filter(
        pk=report.pk
    ).exists()
