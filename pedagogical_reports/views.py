from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from pedagogical_reports.models import PedagogicalReport
from pedagogical_reports.services.report_access import (
    get_accessible_reports,
)
from pedagogical_reports.services.report_status import (
    change_report_status,
)


@login_required
def report_list(request):
    reports = get_accessible_reports(request.user).select_related(
        "learner",
        "teacher__user",
        "subject",
    )

    return render(
        request,
        "pedagogical_reports/report_list.html",
        {"reports": reports},
    )


@login_required
def report_detail(request, report_id):
    reports = get_accessible_reports(request.user)

    report = get_object_or_404(
        reports.select_related(
            "learner",
            "teacher__user",
            "subject",
        ),
        pk=report_id,
    )

    return render(
        request,
        "pedagogical_reports/report_detail.html",
        {"report": report},
    )


@login_required
@require_http_methods(["POST"])
def update_report_status(request, report_id):
    report = get_object_or_404(
        get_accessible_reports(request.user),
        pk=report_id,
    )

    new_status = request.POST.get("status", "")
    comment = request.POST.get("comment", "").strip()

    try:
        change_report_status(
            report_id=report.id,
            new_status=new_status,
            user=request.user,
            comment=comment,
        )
    except PermissionDenied as error:
        raise error
    except Exception as error:
        messages.error(request, str(error))
        return redirect(
            "pedagogical_reports:report_detail",
            report_id=report.id,
        )

    messages.success(
        request,
        "Situação do relatório atualizada com sucesso.",
    )

    return redirect(
        "pedagogical_reports:report_detail",
        report_id=report.id,
    )
