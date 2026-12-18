from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.utils import timezone

from pedagogical_reports.models import PedagogicalReport, ReportHistory


TEACHER_TRANSITIONS = {
    "DRAFT": ["SENT"],
    "CORRECTION": ["SENT"],
}

ADMIN_TRANSITIONS = {
    "SENT": ["VIEWED", "UNDER_REVIEW", "ARCHIVED"],
    "VIEWED": ["UNDER_REVIEW", "ARCHIVED"],
    "UNDER_REVIEW": ["CORRECTION", "RESPONDED", "ARCHIVED"],
    "CORRECTION": ["ARCHIVED"],
    "RESPONDED": ["ARCHIVED"],
    "ARCHIVED": [],
}


@transaction.atomic
def change_report_status(
    report_id,
    new_status,
    user=None,
    comment="",
):
    if user is None or not user.is_authenticated or not user.is_active:
        raise PermissionDenied(
            "É necessário estar autenticado para alterar o relatório."
        )

    report = (
        PedagogicalReport.objects
        .select_for_update()
        .get(pk=report_id)
    )

    valid_statuses = dict(PedagogicalReport.Status.choices)

    if new_status not in valid_statuses:
        raise ValidationError("Situação inválida.")

    previous_status = report.status

    if previous_status == new_status:
        raise ValidationError(
            "O relatório já está nessa situação."
        )

    is_admin = (
        user.is_superuser
        or user.role == "ADMIN"
    )

    if is_admin:
        allowed = ADMIN_TRANSITIONS.get(previous_status, [])

    elif user.role == "TEACHER":
        try:
            teacher_profile = user.teacher_profile
        except Exception:
            raise PermissionDenied(
                "Esta conta não possui perfil de professor."
            )

        if teacher_profile.status != "ACTIVE":
            raise PermissionDenied(
                "O perfil do professor não está ativo."
            )

        if report.teacher_id != teacher_profile.id:
            raise PermissionDenied(
                "Você só pode alterar seus próprios relatórios."
            )

        allowed = TEACHER_TRANSITIONS.get(previous_status, [])

    else:
        raise PermissionDenied(
            "Seu perfil não possui permissão para esta operação."
        )

    if new_status not in allowed:
        raise PermissionDenied(
            "Seu perfil não pode realizar esta mudança de situação."
        )

    report.status = new_status

    if new_status == "SENT":
        report.sent_at = timezone.now()

    report.save(
        update_fields=[
            "status",
            "sent_at",
            "updated_at",
        ]
    )

    history = ReportHistory.objects.create(
        report=report,
        previous_status=previous_status,
        new_status=new_status,
        comment=comment,
        changed_by=user,
    )

    return report, history
