import calendar
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from learning_tasks.models import GuardianActivitySubmission, LearningActivity
from academics.models import AttendanceRecord
from school_services.models import (
    FinancialEntry,
    SchoolNotice,
    StudentDocument,
    StudentProgress,
)
from learners.models import Guardian, Learner
from pedagogical_reports.models import PedagogicalReport
from school_data.models import Enrollment
from user_accounts.forms import (
    GuardianActivitySubmissionForm,
    GuardianAuthenticationForm,
)
from user_accounts.access import is_school_admin


class GuardianLoginView(LoginView):
    authentication_form = GuardianAuthenticationForm
    template_name = "user_accounts/guardian_login.html"
    next_page = reverse_lazy("user_accounts:guardian_dashboard")

    def dispatch(self, request, *args, **kwargs):
        if is_school_admin(request.user):
            return redirect("user_accounts:guardian_dashboard")
        if (
            request.user.is_authenticated
            and request.user.role == "GUARDIAN"
            and Guardian.objects.filter(user=request.user).exists()
        ):
            return redirect("user_accounts:guardian_dashboard")
        return super().dispatch(request, *args, **kwargs)


def _month_selection(request):
    today = timezone.localdate()
    try:
        year = int(request.GET.get("year", today.year))
        month = int(request.GET.get("month", today.month))
        if not 1 <= month <= 12 or not 1 <= year <= 9999:
            raise ValueError
    except (TypeError, ValueError):
        year, month = today.year, today.month

    last_day = calendar.monthrange(year, month)[1]
    try:
        day = int(request.GET.get("day", today.day if (year, month) == (today.year, today.month) else 1))
        if not 1 <= day <= last_day:
            raise ValueError
    except (TypeError, ValueError):
        day = 1

    return year, month, day, date(year, month, 1), date(year, month, last_day)


@login_required(login_url="user_accounts:guardian_login")
def guardian_dashboard(request):
    is_admin_view = is_school_admin(request.user)
    if not is_admin_view and request.user.role != "GUARDIAN":
        raise PermissionDenied("Esta área é exclusiva para responsáveis.")

    guardian = None if is_admin_view else Guardian.objects.filter(user=request.user).first()
    if guardian is None and not is_admin_view:
        raise PermissionDenied("Não há um cadastro de responsável vinculado a esta conta.")

    year, month, day, month_start, month_end = _month_selection(request)
    selected_date = date(year, month, day)
    children = list(
        Learner.objects.all().order_by("name")
        if is_admin_view
        else guardian.students.all().order_by("name")
    )
    child_ids = [child.pk for child in children]
    today = timezone.localdate()
    attendance_window_start = today - timedelta(days=29)
    attendance_by_child = {
        row["learner_id"]: row
        for row in AttendanceRecord.objects.filter(
            learner_id__in=child_ids,
            attendance_date__range=(attendance_window_start, today),
        )
        .values("learner_id")
        .annotate(
            total=Count("pk"),
            present=Count(
                "pk",
                filter=Q(status=AttendanceRecord.Status.PRESENT),
            ),
        )
    }
    child_attendance_summaries = []
    for child in children:
        attendance = attendance_by_child.get(
            child.pk,
            {"total": 0, "present": 0},
        )
        total = attendance["total"]
        present = attendance["present"]
        child_attendance_summaries.append(
            {
                "child": child,
                "total": total,
                "present": present,
                "percentage": round(present * 100 / total) if total else None,
            }
        )

    recent_absences = (
        AttendanceRecord.objects.filter(
            learner_id__in=child_ids,
            status=AttendanceRecord.Status.ABSENT,
            attendance_date__range=(attendance_window_start, today),
        )
        .select_related("learner", "classroom")
        .order_by("-attendance_date", "learner__name")[:10]
    )
    due_financial_entries = (
        FinancialEntry.objects.filter(
            learner_id__in=child_ids,
            kind=FinancialEntry.Kind.CHARGE,
            status__in=(FinancialEntry.Status.OPEN, FinancialEntry.Status.OVERDUE),
            due_date__lte=today + timedelta(days=7),
        )
        .select_related("learner")
        .order_by("due_date", "learner__name")[:20]
    )

    child_reports = []
    for child in children:
        reports = PedagogicalReport.objects.filter(
            learner=child,
            start_date__lte=month_end,
            end_date__gte=month_start,
        )
        if not is_admin_view:
            reports = reports.exclude(status=PedagogicalReport.Status.DRAFT)
        report = reports.select_related("teacher__user", "subject").first()
        child_reports.append({"child": child, "report": report})

    events_by_day = {number: [] for number in range(1, month_end.day + 1)}
    activities = (
        LearningActivity.objects.filter(
            due_date__range=(month_start, month_end),
            **({} if is_admin_view else {"is_shared": True}),
        )
        .filter(
            Q(learners__in=child_ids)
            | Q(
                classrooms__enrollments__learner__in=child_ids,
                classrooms__enrollments__status="ACTIVE",
            )
        )
        .select_related("teacher__user", "subject")
        .distinct()
    )
    for activity in activities:
        for child in children:
            individually_assigned = activity.learners.filter(pk=child.pk).exists()
            assigned_to_class = activity.classrooms.filter(
                enrollments__learner=child,
                enrollments__status="ACTIVE",
            ).exists()
            if individually_assigned or assigned_to_class:
                events_by_day[activity.due_date.day].append(
                    {
                        "title": activity.title,
                        "description": activity.description,
                        "child": child,
                        "subject": activity.subject,
                        "teacher": activity.teacher,
                        "attachment": activity.attachment,
                        "kind": "Atividade da escola",
                    }
                )

    submissions = (
        GuardianActivitySubmission.objects.filter(
            learner__in=child_ids,
            activity_date__range=(month_start, month_end),
        ).filter(**({} if is_admin_view else {"guardian": guardian}))
        .select_related("learner")
    )
    for submission in submissions:
        events_by_day[submission.activity_date.day].append(
            {
                "title": submission.title,
                "description": submission.description,
                "child": submission.learner,
                "subject": None,
                "teacher": None,
                "attachment": submission.attachment,
                "kind": "Informada pela família",
            }
        )

    weeks = []
    for week in calendar.monthcalendar(year, month):
        weeks.append(
            [
                {
                    "day": number or "",
                    "count": len(events_by_day[number]) if number else 0,
                    "selected": number == day,
                }
                for number in week
            ]
        )

    month_names = (
        "janeiro", "fevereiro", "março", "abril", "maio", "junho",
        "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
    )
    if month == 1:
        previous_month = date(year - 1, 12, 1) if year > 1 else date(1, 1, 1)
    else:
        previous_month = date(year, month - 1, 1)

    if month == 12:
        next_month = date(year + 1, 1, 1) if year < 9999 else date(9999, 12, 1)
    else:
        next_month = date(year, month + 1, 1)

    return render(
        request,
        "user_accounts/guardian_dashboard.html",
        {
            "guardian": guardian,
            "portal_name": (
                request.user.get_full_name() or request.user.email
                if is_admin_view
                else guardian.name
            ),
            "is_admin_view": is_admin_view,
            "children": children,
            "today": today,
            "child_attendance_summaries": child_attendance_summaries,
            "recent_absences": recent_absences,
            "due_financial_entries": due_financial_entries,
            "child_reports": child_reports,
            "selected_date": selected_date,
            "year": year,
            "month": month,
            "month_name": month_names[month - 1],
            "weeks": weeks,
            "weekdays": ("seg", "ter", "qua", "qui", "sex", "sáb", "dom"),
            "events": events_by_day[day],
            "previous_month": previous_month,
            "next_month": next_month,
            "activity_form": GuardianActivitySubmissionForm(guardian=guardian) if guardian else None,
            "child_attendance": AttendanceRecord.objects.filter(learner__in=child_ids).select_related("learner", "classroom").order_by("-attendance_date")[:30],
            "child_progress": StudentProgress.objects.filter(
                learner__in=child_ids,
                **({} if is_admin_view else {"visible_to_guardian": True}),
            ).select_related("learner", "teacher__user").order_by("-recorded_on")[:30],
            "child_documents": StudentDocument.objects.filter(
                learner__in=child_ids,
                **({} if is_admin_view else {"visible_to_guardian": True}),
            ).select_related("learner").order_by("-uploaded_at")[:30],
            "family_notices": SchoolNotice.objects.filter(
                **({"active": True} if is_admin_view else {"active": True, "visible_to_guardians": True})
            )[:10],
        },
    )


@login_required(login_url="user_accounts:guardian_login")
def guardian_classrooms(request):
    is_admin_view = is_school_admin(request.user)
    if not is_admin_view and request.user.role != "GUARDIAN":
        raise PermissionDenied("Esta área é exclusiva para responsáveis.")

    guardian = None if is_admin_view else Guardian.objects.filter(user=request.user).first()
    if guardian is None and not is_admin_view:
        raise PermissionDenied("Não há um cadastro de responsável vinculado a esta conta.")

    learners = list(
        Learner.objects.select_related("school").all().order_by("name")
        if is_admin_view
        else guardian.students.select_related("school").order_by("name")
    )
    learner_ids = [learner.pk for learner in learners]
    enrollments = list(
        Enrollment.objects.filter(
            learner_id__in=learner_ids,
            learner__status=Learner.Status.ACTIVE,
            classroom__is_active=True,
            status=Enrollment.Status.ACTIVE,
        )
        .select_related("classroom", "learner")
        .order_by("learner__name")
    )
    enrollments_by_learner = {
        enrollment.learner_id: enrollment for enrollment in enrollments
    }

    classmates_by_classroom = {}
    if enrollments:
        classroom_ids = {enrollment.classroom_id for enrollment in enrollments}
        classroom_rosters = Enrollment.objects.filter(
            classroom_id__in=classroom_ids,
            classroom__is_active=True,
            learner__status=Learner.Status.ACTIVE,
            status=Enrollment.Status.ACTIVE,
        ).select_related("learner").order_by("learner__name")
        for enrollment in classroom_rosters:
            classmates_by_classroom.setdefault(
                enrollment.classroom_id,
                [],
            ).append(enrollment.learner)

    classroom_cards = []
    for learner in learners:
        enrollment = enrollments_by_learner.get(learner.pk)
        classmates = (
            [
                classmate
                for classmate in classmates_by_classroom[enrollment.classroom_id]
                if classmate.pk != learner.pk
            ]
            if enrollment
            else []
        )
        classroom_cards.append(
            {
                "learner": learner,
                "classroom": enrollment.classroom if enrollment else None,
                "legacy_classroom": learner.classroom if not enrollment else "",
                "grade": enrollment.classroom.grade if enrollment else learner.grade,
                "classmates": classmates,
            }
        )

    return render(
        request,
        "user_accounts/guardian_classrooms.html",
        {
            "classroom_cards": classroom_cards,
            "is_admin_view": is_admin_view,
        },
    )


@login_required(login_url="user_accounts:guardian_login")
@require_http_methods(["POST"])
def submit_guardian_activity(request):
    if is_school_admin(request.user) or request.user.role != "GUARDIAN":
        raise PermissionDenied("Esta área é exclusiva para responsáveis.")

    guardian = Guardian.objects.filter(user=request.user).first()
    if guardian is None:
        raise PermissionDenied("Não há um cadastro de responsável vinculado a esta conta.")

    form = GuardianActivitySubmissionForm(
        request.POST,
        request.FILES,
        guardian=guardian,
    )
    if not form.is_valid():
        for error in form.errors.values():
            messages.error(request, error.as_text())
        return redirect("user_accounts:guardian_dashboard")

    submission = form.save(commit=False)
    submission.guardian = guardian
    submission.save()
    messages.success(request, "Atividade enviada aos professores.")
    return redirect(
        f"{reverse_lazy('user_accounts:guardian_dashboard')}?"
        f"year={submission.activity_date.year}&month={submission.activity_date.month}"
        f"&day={submission.activity_date.day}#calendario"
    )
