from datetime import date

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.views import LoginView
from django.apps import apps
from django.core.exceptions import PermissionDenied
from django.db.models.deletion import ProtectedError
from django.db.models import Avg, Count, Q
from django.forms import CheckboxSelectMultiple, modelform_factory
from django.forms.models import inlineformset_factory
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone

from academics.forms import AttendanceOverviewFilterForm, OwnerAuthenticationForm
from academics.models import AttendanceRecord
from educators.models import TeacherProfile
from learning_tasks.models import LearningActivity
from learners.models import Learner
from pedagogical_reports.models import PedagogicalReport
from school_data.models import Classroom, Enrollment, School, SupportNeed
from school_data.models import ClassroomSubject
from school_services.models import FinancialEntry, ScheduleEvent, SchoolNotice, StudentProgress


class OwnerLoginView(LoginView):
    authentication_form = OwnerAuthenticationForm
    template_name = "academics/admin_login.html"
    next_page = reverse_lazy("academics:admin_dashboard")

    def dispatch(self, request, *args, **kwargs):
        if (
            request.user.is_authenticated
            and request.user.is_active
            and request.user.is_staff
            and request.user.is_superuser
        ):
            return redirect("academics:admin_dashboard")
        return super().dispatch(request, *args, **kwargs)


@login_required(login_url="academics:admin_login")
def admin_dashboard(request):
    if not request.user.is_active or not request.user.is_superuser:
        raise PermissionDenied("Apenas superusuários podem acessar a gestão escolar.")

    today = timezone.localdate()
    month_start = date(today.year, today.month, 1)
    monthly_records = AttendanceRecord.objects.filter(
        attendance_date__range=(month_start, today)
    )
    attendance_counts = monthly_records.aggregate(
        total=Count("id"),
        present=Count("id", filter=Q(status=AttendanceRecord.Status.PRESENT)),
        absent=Count("id", filter=Q(status=AttendanceRecord.Status.ABSENT)),
    )
    attendance_percent = (
        round(attendance_counts["present"] * 100 / attendance_counts["total"])
        if attendance_counts["total"]
        else 0
    )

    return render(
        request,
        "academics/admin_dashboard.html",
        {
            "administrator_name": request.user.get_full_name() or "Tia Silvana",
            "active_learners": Learner.objects.filter(
                status=Learner.Status.ACTIVE
            ).count(),
            "present_today": AttendanceRecord.objects.filter(attendance_date=today, status=AttendanceRecord.Status.PRESENT).count(),
            "pending_activities": LearningActivity.objects.filter(due_date__gte=today).count(),
            "birthdays": Learner.objects.filter(status=Learner.Status.ACTIVE, birth_date__month=today.month, birth_date__day__gte=today.day).order_by("birth_date__day")[:8],
            "classroom_progress": list(StudentProgress.objects.values("learner__classroom").exclude(learner__classroom="").annotate(reading_avg=Avg("reading_score"), writing_avg=Avg("writing_score"), mathematics_avg=Avg("mathematics_score"), records=Count("id")).order_by("learner__classroom")[:8]),
            "open_financial_count": FinancialEntry.objects.filter(status__in=[FinancialEntry.Status.OPEN, FinancialEntry.Status.OVERDUE]).count(),
            "upcoming_events": ScheduleEvent.objects.filter(starts_at__date__gte=today).order_by("starts_at")[:5],
            "latest_notices": SchoolNotice.objects.filter(active=True).order_by("-published_at")[:4],
            "progress_records_count": StudentProgress.objects.count(),
            "active_teachers": TeacherProfile.objects.filter(
                status=TeacherProfile.Status.ACTIVE
            ).count(),
            "active_classrooms": Classroom.objects.filter(is_active=True).count(),
            "upcoming_activity_count": LearningActivity.objects.filter(
                due_date__gte=today
            ).count(),
            "upcoming_activities": LearningActivity.objects.filter(
                due_date__gte=today
            )
            .select_related("subject", "teacher__user")
            .order_by("due_date", "title")[:3],
            "recent_reports": PedagogicalReport.objects.select_related(
                "learner", "subject"
            )[:3],
            "attendance_counts": attendance_counts,
            "attendance_percent": attendance_percent,
            "month_name": (
                "janeiro", "fevereiro", "março", "abril", "maio", "junho",
                "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
            )[today.month - 1],
            "today": today,
            "admin_active_page": "dashboard",
        },
    )


@login_required(login_url="academics:admin_login")
def attendance_overview(request):
    if not request.user.is_active or not request.user.is_superuser:
        raise PermissionDenied("Apenas superusuários podem consultar a frequência.")

    form = AttendanceOverviewFilterForm(request.GET or None)
    if form.is_valid():
        attendance_date = form.cleaned_data["attendance_date"]
        classroom = form.cleaned_data["classroom"]
    else:
        attendance_date = timezone.localdate()
        classroom = None

    records = AttendanceRecord.objects.filter(
        attendance_date=attendance_date
    ).select_related("classroom", "learner", "recorded_by__user")
    if classroom:
        records = records.filter(classroom=classroom)

    summary = records.values(
        "classroom_id",
        "classroom__name",
    ).annotate(
        total=Count("id"),
        present=Count("id", filter=Q(status=AttendanceRecord.Status.PRESENT)),
        absent=Count("id", filter=Q(status=AttendanceRecord.Status.ABSENT)),
        late=Count("id", filter=Q(status=AttendanceRecord.Status.LATE)),
        excused=Count("id", filter=Q(status=AttendanceRecord.Status.EXCUSED)),
    ).order_by("classroom__name")
    totals = records.aggregate(
        total=Count("id"),
        present=Count("id", filter=Q(status=AttendanceRecord.Status.PRESENT)),
        absent=Count("id", filter=Q(status=AttendanceRecord.Status.ABSENT)),
        late=Count("id", filter=Q(status=AttendanceRecord.Status.LATE)),
        excused=Count("id", filter=Q(status=AttendanceRecord.Status.EXCUSED)),
    )

    return render(
        request,
        "academics/attendance_overview.html",
        {
            "form": form,
            "attendance_date": attendance_date,
            "summary": summary,
            "totals": totals,
            "records": records,
        },
    )


@login_required(login_url="academics:admin_login")
def print_activity(request, activity_id):
    if not request.user.is_active or not request.user.is_superuser:
        raise PermissionDenied("Apenas a administração pode imprimir atividades.")
    activity = get_object_or_404(LearningActivity.objects.select_related("subject", "teacher__user"), pk=activity_id)
    return render(request, "academics/activity_print.html", {"activity": activity})


@login_required(login_url="academics:admin_login")
def management_model(request, app_label, model_name, object_id=None):
    if not request.user.is_active or not request.user.is_superuser:
        raise PermissionDenied("Apenas superusuários podem acessar esta gestão.")

    try:
        model = apps.get_model(app_label, model_name)
    except LookupError as error:
        raise Http404("Tipo de cadastro não encontrado.") from error

    is_classroom = model is Classroom
    if is_classroom:
        form_class = modelform_factory(model, exclude=("subjects",))
    elif model is Learner:
        form_class = modelform_factory(
            model,
            fields="__all__",
            widgets={"support_needs": CheckboxSelectMultiple()},
        )
    else:
        form_class = modelform_factory(model, fields="__all__")
    classroom_subject_formset = inlineformset_factory(
        Classroom,
        ClassroomSubject,
        fields=("subject", "teachers"),
        extra=1,
        can_delete=True,
    ) if is_classroom else None
    instance = get_object_or_404(model, pk=object_id) if object_id else None
    formset = None

    if request.method == "POST":
        if request.POST.get("delete") == "1" and instance:
            if model is Learner:
                instance.status = Learner.Status.INACTIVE
                instance.save(update_fields=["status", "updated_at"])
                messages.success(
                    request,
                    "Aluno arquivado. O histórico e os vínculos foram preservados.",
                )
                return redirect(
                    "academics:management_model_list",
                    app_label=app_label,
                    model_name=model_name,
                )
            else:
                try:
                    instance.delete()
                except ProtectedError:
                    messages.error(
                        request,
                        "Este registro está vinculado a outros dados e não pode ser excluído. "
                        "Arquive ou desvincule os registros relacionados primeiro.",
                    )
                    form = form_class(instance=instance)
                    if classroom_subject_formset:
                        formset = classroom_subject_formset(
                            instance=instance,
                            prefix="subjects",
                        )
                else:
                    messages.success(request, "Registro excluído.")
                    return redirect(
                        "academics:management_model_list",
                        app_label=app_label,
                        model_name=model_name,
                    )
        else:
            form = form_class(request.POST, request.FILES, instance=instance)
            if classroom_subject_formset:
                formset = classroom_subject_formset(
                    request.POST,
                    instance=instance or Classroom(),
                    prefix="subjects",
                )
            if form.is_valid() and (formset is None or formset.is_valid()):
                saved_instance = form.save()
                if formset is not None:
                    formset.instance = saved_instance
                    formset.save()
                messages.success(request, "Cadastro salvo com sucesso.")
                return redirect("academics:management_model_list", app_label=app_label, model_name=model_name)
    else:
        form = form_class(instance=instance)
        if classroom_subject_formset:
            formset = classroom_subject_formset(
                instance=instance or Classroom(),
                prefix="subjects",
            )

    queryset = model._default_manager.all()
    show_class_filters = model in {Classroom, Enrollment, Learner}
    show_support_filter = model is Learner
    schools = School.objects.order_by("name") if show_class_filters else School.objects.none()
    support_need_options = (
        SupportNeed.objects.filter(is_active=True).order_by("sort_order", "name")
        if show_support_filter
        else SupportNeed.objects.none()
    )
    classrooms = (
        Classroom.objects.select_related("school").order_by("school__name", "name")
        if show_class_filters
        else Classroom.objects.none()
    )
    selected_school = request.GET.get("school", "")
    selected_classroom = request.GET.get("classroom", "")
    selected_support_need = request.GET.get("support_need", "")
    if selected_support_need and (
        not selected_support_need.isdecimal()
        or not support_need_options.filter(pk=selected_support_need).exists()
    ):
        selected_support_need = ""
    if selected_school and (
        selected_school != "unassigned"
        and (
            not selected_school.isdecimal()
            or not schools.filter(pk=selected_school).exists()
        )
    ):
        selected_school = ""
    if selected_classroom and (
        not selected_classroom.isdecimal()
        or not classrooms.filter(pk=selected_classroom).exists()
    ):
        selected_classroom = ""

    if selected_school:
        if selected_school == "unassigned":
            classrooms = classrooms.filter(school__isnull=True)
        else:
            classrooms = classrooms.filter(school_id=selected_school)
        if selected_classroom and not classrooms.filter(
            pk=selected_classroom
        ).exists():
            selected_classroom = ""
        if model is Classroom:
            queryset = (
                queryset.filter(school__isnull=True)
                if selected_school == "unassigned"
                else queryset.filter(school_id=selected_school)
            )
        elif model is Learner:
            queryset = (
                queryset.filter(school__isnull=True)
                if selected_school == "unassigned"
                else queryset.filter(school_id=selected_school)
            )
        elif model is Enrollment:
            queryset = (
                queryset.filter(classroom__school__isnull=True)
                if selected_school == "unassigned"
                else queryset.filter(classroom__school_id=selected_school)
            )
    if selected_classroom:
        if model is Classroom:
            queryset = queryset.filter(pk=selected_classroom)
        elif model is Learner:
            queryset = queryset.filter(
                enrollments__classroom_id=selected_classroom,
                enrollments__status=Enrollment.Status.ACTIVE,
            ).distinct()
        elif model is Enrollment:
            queryset = queryset.filter(classroom_id=selected_classroom)
    if selected_support_need:
        queryset = queryset.filter(
            support_needs__pk=selected_support_need
        ).distinct()

    search = request.GET.get("q", "").strip()
    if search:
        text_fields = [
            field.name
            for field in model._meta.fields
            if field.get_internal_type() in {"CharField", "TextField", "EmailField"}
        ]
        if text_fields:
            query = Q()
            for field_name in text_fields:
                query |= Q(**{f"{field_name}__icontains": search})
            queryset = queryset.filter(query)
    if not queryset.ordered:
        queryset = queryset.order_by("pk")

    page = Paginator(queryset, 25).get_page(request.GET.get("page"))
    return render(
        request,
        "academics/management_model.html",
        {
            "form": form,
            "formset": formset,
            "instance": instance,
            "object_list": page.object_list,
            "page_obj": page,
            "model_name": model._meta.verbose_name_plural.capitalize(),
            "model_name_singular": model._meta.verbose_name.capitalize(),
            "app_label": app_label,
            "model_name_key": model_name,
            "search": search,
            "show_class_filters": show_class_filters,
            "show_support_filter": show_support_filter,
            "filter_schools": schools,
            "filter_classrooms": classrooms,
            "support_need_options": support_need_options,
            "selected_school": selected_school,
            "selected_classroom": selected_classroom,
            "selected_support_need": selected_support_need,
            "today": timezone.localdate(),
            "admin_active_page": "",
        },
    )
