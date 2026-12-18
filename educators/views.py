from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST

from academics.forms import AttendanceMarkForm, AttendanceSelectionForm
from academics.models import AttendanceRecord
from educators.access import active_teacher_profile_for
from educators.models import TeacherProfile
from educators.forms import (
    AssessmentForm,
    LearnerForm,
    LessonForm,
    ProgressForm,
    TeacherActivityForm,
    TeacherAuthenticationForm,
)
from learning_tasks.models import (
    Assessment,
    AssessmentResult,
    GuardianActivitySubmission,
    LearningActivity,
)
from learners.models import Guardian, Learner, LearnerGuardian
from school_data.models import Classroom, Enrollment, SupportNeed
from school_services.models import ScheduleEvent, StudentProgress
from user_accounts.access import is_school_admin


class TeacherLoginView(LoginView):
    authentication_form = TeacherAuthenticationForm
    template_name = "educators/teacher_login.html"
    next_page = reverse_lazy("educators:teacher_dashboard")

    def dispatch(self, request, *args, **kwargs):
        if is_school_admin(request.user) or active_teacher_profile_for(request.user) is not None:
            return redirect("educators:teacher_dashboard")
        return super().dispatch(request, *args, **kwargs)


class TeacherLogoutView(LogoutView):
    next_page = reverse_lazy("educators:teacher_login")


@login_required(login_url="educators:teacher_login")
def guardian_activity_inbox(request):
    teacher = _active_teacher_for_request(request)
    is_admin_view = is_school_admin(request.user)
    if teacher is None:
        raise PermissionDenied(
            "Esta área é exclusiva para professores e administradores com "
            "perfil de professor ativo."
        )

    submissions = (
        GuardianActivitySubmission.objects.all()
        if is_admin_view
        else GuardianActivitySubmission.objects.filter(
            Q(learner__teachers=teacher)
            | Q(
                learner__enrollments__classroom__subject_assignments__teachers=teacher,
                learner__enrollments__status=Enrollment.Status.ACTIVE,
            ),
        )
        .select_related("guardian", "learner")
        .distinct()
        .order_by("-submitted_at")
    )
    return render(
        request,
        "educators/guardian_activity_inbox.html",
        {"submissions": submissions, "teacher_area": True, "is_admin_view": is_admin_view},
    )


def _active_teacher_for_request(request):
    teacher = active_teacher_profile_for(request.user)
    if teacher is None and is_school_admin(request.user):
        teacher, _ = TeacherProfile.objects.get_or_create(
            user=request.user,
            defaults={"status": TeacherProfile.Status.ACTIVE},
        )
    if teacher is None:
        raise PermissionDenied(
            "Esta área é exclusiva para professores e administradores com "
            "perfil de professor ativo."
        )
    return teacher


def _teacher_learners(teacher):
    if is_school_admin(teacher.user):
        return Learner.objects.all()
    return Learner.objects.filter(
        Q(teachers=teacher)
        | Q(
            enrollments__classroom__subject_assignments__teachers=teacher,
            enrollments__status=Enrollment.Status.ACTIVE,
        )
    ).distinct()


def _teacher_classrooms(teacher):
    if is_school_admin(teacher.user):
        return Classroom.objects.filter(is_active=True)
    return Classroom.objects.filter(is_active=True).filter(
        Q(subject_assignments__teachers=teacher)
        | Q(
            enrollments__learner__teachers=teacher,
            enrollments__status=Enrollment.Status.ACTIVE,
        )
    ).distinct()


@login_required(login_url="educators:teacher_login")
def teacher_dashboard(request):
    teacher = _active_teacher_for_request(request)
    is_admin_view = is_school_admin(request.user)
    today = timezone.localdate()
    learners = _teacher_learners(teacher).filter(status=Learner.Status.ACTIVE)
    today_lessons = ScheduleEvent.objects.filter(
        starts_at__date=today,
        **({} if is_admin_view else {"teacher": teacher}),
    ).select_related("subject", "classroom").order_by("starts_at")
    activities = LearningActivity.objects.filter(**({} if is_admin_view else {"teacher": teacher}))
    attendance = AttendanceRecord.objects.filter(
        learner__in=learners,
        **({} if is_admin_view else {"recorded_by": teacher}),
    )
    total = attendance.count()
    present = attendance.filter(status=AttendanceRecord.Status.PRESENT).count()
    attendance_percent = round(present * 100 / total) if total else 0
    progress = StudentProgress.objects.filter(
        learner__in=learners,
        **({} if is_admin_view else {"teacher": teacher}),
    )
    averages = progress.aggregate(
        reading=Avg("reading_score"),
        writing=Avg("writing_score"),
        mathematics=Avg("mathematics_score"),
    )

    return render(request, "educators/teacher_dashboard.html", {
        "teacher_area": True,
        "is_admin_view": is_admin_view,
        "student_count": learners.count(),
        "today_lesson_count": today_lessons.count(),
        "pending_activity_count": activities.filter(workflow_status=LearningActivity.WorkflowStatus.PENDING).count(),
        "completed_activity_count": activities.filter(workflow_status=LearningActivity.WorkflowStatus.COMPLETED).count(),
        "attendance_percent": attendance_percent,
        "today_lessons": today_lessons,
        "upcoming_lessons": ScheduleEvent.objects.filter(
            starts_at__date__gt=today,
            **({} if is_admin_view else {"teacher": teacher}),
        ).select_related("subject", "classroom").order_by("starts_at")[:6],
        "progress_averages": averages,
        "recent_progress": progress.select_related("learner").order_by("-recorded_on")[:5],
    })


@login_required(login_url="educators:teacher_login")
def teacher_students(request):
    teacher = _active_teacher_for_request(request)
    learners = _teacher_learners(teacher)
    search = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    classroom = request.GET.get("classroom", "")
    support_need = request.GET.get("support_need", "")
    support_need_choices = SupportNeed.objects.filter(is_active=True).order_by(
        "sort_order",
        "name",
    )
    if support_need and (
        not support_need.isdecimal()
        or not support_need_choices.filter(pk=support_need).exists()
    ):
        support_need = ""
    if search:
        learners = learners.filter(Q(name__icontains=search) | Q(code__icontains=search))
    if status:
        learners = learners.filter(status=status)
    if classroom:
        learners = learners.filter(classroom__icontains=classroom)
    if support_need:
        learners = learners.filter(support_needs__pk=support_need).distinct()

    return render(request, "educators/teacher_students.html", {
        "teacher_area": True,
        "learners": learners.order_by("name"),
        "search": search,
        "status_filter": status,
        "classroom_filter": classroom,
        "support_need_filter": support_need,
        "support_need_choices": support_need_choices,
        "status_choices": Learner.Status.choices,
    })


@login_required(login_url="educators:teacher_login")
def teacher_student_detail(request, learner_id):
    teacher = _active_teacher_for_request(request)
    is_admin_view = is_school_admin(request.user)
    learner = get_object_or_404(_teacher_learners(teacher), pk=learner_id)
    attendance = AttendanceRecord.objects.filter(learner=learner).order_by("-attendance_date")
    total_attendance = attendance.count()
    present_attendance = attendance.filter(status=AttendanceRecord.Status.PRESENT).count()
    attendance_percent = round(present_attendance * 100 / total_attendance) if total_attendance else 0
    guardian_links = LearnerGuardian.objects.filter(learner=learner).select_related("guardian")

    return render(request, "educators/teacher_student_detail.html", {
        "teacher_area": True,
        "learner": learner,
        "guardian_links": guardian_links,
        "attendance": attendance[:30],
        "attendance_percent": attendance_percent,
        "progress_entries": StudentProgress.objects.filter(learner=learner, **({} if is_admin_view else {"teacher": teacher})).order_by("-recorded_on"),
        "assessments": AssessmentResult.objects.filter(learner=learner, **({} if is_admin_view else {"assessment__teacher": teacher})).select_related("assessment").order_by("-assessment__assessment_date"),
        "activities": LearningActivity.objects.filter(learners=learner, **({} if is_admin_view else {"teacher": teacher})).order_by("-created_at"),
    })


@login_required(login_url="educators:teacher_login")
def teacher_student_edit(request, learner_id=None):
    teacher = _active_teacher_for_request(request)
    learner = get_object_or_404(_teacher_learners(teacher), pk=learner_id) if learner_id else None
    guardian_link = LearnerGuardian.objects.select_related("guardian").filter(learner=learner, is_primary=True).first() if learner else None
    guardian = guardian_link.guardian if guardian_link else None

    if request.method == "POST":
        form = LearnerForm(request.POST, request.FILES, instance=learner, guardian=guardian)
        if form.is_valid():
            learner = form.save()
            learner.teachers.add(teacher)
            guardian_name = form.cleaned_data["guardian_name"].strip()
            guardian_phone = form.cleaned_data["guardian_phone"].strip()
            guardian_email = form.cleaned_data["guardian_email"].strip()
            guardian_address = form.cleaned_data["guardian_address"].strip()
            if guardian_name or guardian_phone or guardian_email or guardian_address:
                if guardian is None:
                    guardian = Guardian.objects.create(
                        name=guardian_name or "Responsável",
                        phone=guardian_phone or "Não informado",
                        email=guardian_email,
                        address=guardian_address,
                    )
                else:
                    guardian.name = guardian_name or guardian.name
                    guardian.phone = guardian_phone or guardian.phone
                    guardian.email = guardian_email
                    guardian.address = guardian_address
                    guardian.save()
                LearnerGuardian.objects.update_or_create(
                    learner=learner,
                    guardian=guardian,
                    defaults={
                        "relationship": form.cleaned_data["relationship"] or "Responsável",
                        "is_primary": True,
                    },
                )
            messages.success(request, "Dados do aluno salvos.")
            return redirect("educators:teacher_student_detail", learner_id=learner.pk)
    else:
        form = LearnerForm(instance=learner, guardian=guardian)

    return render(request, "educators/teacher_student_form.html", {
        "teacher_area": True,
        "form": form,
        "learner": learner,
    })


@login_required(login_url="educators:teacher_login")
@require_POST
def teacher_student_archive(request, learner_id):
    teacher = _active_teacher_for_request(request)
    learner = get_object_or_404(_teacher_learners(teacher), pk=learner_id)
    learner.status = Learner.Status.INACTIVE
    learner.save(update_fields=["status", "updated_at"])
    messages.success(request, f'{learner.name} foi arquivado.')
    return redirect("educators:teacher_students")


@login_required(login_url="educators:teacher_login")
def teacher_lessons(request):
    teacher = _active_teacher_for_request(request)
    is_admin_view = is_school_admin(request.user)
    selected_date = request.GET.get("date", "")
    lessons = ScheduleEvent.objects.filter(**({} if is_admin_view else {"teacher": teacher})).select_related("subject", "classroom")
    if selected_date:
        lessons = lessons.filter(starts_at__date=selected_date)
    lessons = lessons.order_by("starts_at")

    return render(request, "educators/teacher_lessons.html", {
        "teacher_area": True,
        "lessons": lessons,
        "selected_date": selected_date,
    })


@login_required(login_url="educators:teacher_login")
def teacher_lesson_edit(request, event_id=None):
    teacher = _active_teacher_for_request(request)
    event = get_object_or_404(ScheduleEvent, pk=event_id, **({} if is_school_admin(request.user) else {"teacher": teacher})) if event_id else None
    if request.method == "POST":
        form = LessonForm(request.POST, instance=event)
        form.fields["classroom"].queryset = _teacher_classrooms(teacher)
        form.fields["learners"].queryset = _teacher_learners(teacher)
        if form.is_valid():
            event = form.save(commit=False)
            event.teacher = teacher
            event.save()
            form.save_m2m()
            messages.success(request, "Aula salva.")
            return redirect("educators:teacher_lessons")
    else:
        form = LessonForm(instance=event)
        form.fields["classroom"].queryset = _teacher_classrooms(teacher)
        form.fields["learners"].queryset = _teacher_learners(teacher)

    return render(request, "educators/teacher_lesson_form.html", {
        "teacher_area": True,
        "form": form,
        "lesson": event,
    })


@login_required(login_url="educators:teacher_login")
def teacher_activity_edit(request, activity_id=None):
    teacher = _active_teacher_for_request(request)
    activity = get_object_or_404(LearningActivity, pk=activity_id, **({} if is_school_admin(request.user) else {"teacher": teacher})) if activity_id else None
    if request.method == "POST":
        form = TeacherActivityForm(request.POST, request.FILES, instance=activity)
        form.fields["classrooms"].queryset = _teacher_classrooms(teacher)
        form.fields["learners"].queryset = _teacher_learners(teacher)
        if form.is_valid():
            activity = form.save(commit=False)
            activity.teacher = teacher
            activity.save()
            form.save_m2m()
            messages.success(request, "Atividade salva.")
            return redirect("educators:teacher_activity_kanban")
    else:
        form = TeacherActivityForm(instance=activity)
        form.fields["classrooms"].queryset = _teacher_classrooms(teacher)
        form.fields["learners"].queryset = _teacher_learners(teacher)

    return render(request, "educators/teacher_activity_form.html", {
        "teacher_area": True,
        "form": form,
        "activity": activity,
    })


@login_required(login_url="educators:teacher_login")
def teacher_assessments(request):
    teacher = _active_teacher_for_request(request)
    assessments = Assessment.objects.filter(**({} if is_school_admin(request.user) else {"teacher": teacher})).select_related("subject", "classroom").order_by("-assessment_date")
    return render(request, "educators/teacher_assessments.html", {
        "teacher_area": True,
        "assessments": assessments,
    })


@login_required(login_url="educators:teacher_login")
def teacher_assessment_edit(request, assessment_id=None):
    teacher = _active_teacher_for_request(request)
    assessment = get_object_or_404(Assessment, pk=assessment_id, **({} if is_school_admin(request.user) else {"teacher": teacher})) if assessment_id else None
    if request.method == "POST":
        form = AssessmentForm(request.POST, request.FILES, instance=assessment)
        form.fields["classroom"].queryset = _teacher_classrooms(teacher)
        form.fields["learners"].queryset = _teacher_learners(teacher)
        if form.is_valid():
            assessment = form.save(commit=False)
            assessment.teacher = teacher
            assessment.save()
            form.save_m2m()
            messages.success(request, "Avaliação salva.")
            return redirect("educators:teacher_assessment_detail", assessment_id=assessment.pk)
    else:
        form = AssessmentForm(instance=assessment)
        form.fields["classroom"].queryset = _teacher_classrooms(teacher)
        form.fields["learners"].queryset = _teacher_learners(teacher)

    return render(request, "educators/teacher_assessment_form.html", {
        "teacher_area": True,
        "form": form,
        "assessment": assessment,
    })


@login_required(login_url="educators:teacher_login")
def teacher_assessment_detail(request, assessment_id):
    teacher = _active_teacher_for_request(request)
    teacher_scope = {} if is_school_admin(request.user) else {"teacher": teacher}
    assessment = get_object_or_404(
        Assessment.objects.select_related("subject", "classroom"),
        pk=assessment_id,
        **teacher_scope,
    )
    learners = assessment.learners.filter(status=Learner.Status.ACTIVE).order_by("name")
    if request.method == "POST":
        for learner in learners:
            score = request.POST.get(f"score_{learner.pk}", "").strip()
            if score:
                try:
                    numeric_score = float(score)
                    if numeric_score < 0 or numeric_score > float(assessment.maximum_score):
                        raise ValueError
                except (TypeError, ValueError):
                    messages.error(request, f"Nota inválida para {learner.name}.")
                    return redirect("educators:teacher_assessment_detail", assessment_id=assessment.pk)
        for learner in learners:
            score = request.POST.get(f"score_{learner.pk}", "").strip()
            if score:
                AssessmentResult.objects.update_or_create(
                    assessment=assessment,
                    learner=learner,
                    defaults={
                        "score": score,
                        "feedback": request.POST.get(f"feedback_{learner.pk}", "").strip(),
                        "recorded_by": request.user,
                    },
                )
        messages.success(request, "Notas da avaliação salvas.")
        return redirect("educators:teacher_assessment_detail", assessment_id=assessment.pk)

    result_map = {result.learner_id: result for result in assessment.results.all()}
    return render(request, "educators/teacher_assessment_detail.html", {
        "teacher_area": True,
        "assessment": assessment,
        "learners": learners,
        "result_map": result_map,
    })


@login_required(login_url="educators:teacher_login")
def teacher_diary(request):
    teacher = _active_teacher_for_request(request)
    is_admin_view = is_school_admin(request.user)
    learner_id = request.GET.get("learner", "")
    entries = StudentProgress.objects.filter(**({} if is_admin_view else {"teacher": teacher})).select_related("learner").order_by("-recorded_on")
    if learner_id:
        entries = entries.filter(learner_id=learner_id)
    return render(request, "educators/teacher_diary.html", {
        "teacher_area": True,
        "entries": entries,
        "learners": _teacher_learners(teacher).order_by("name"),
        "learner_filter": learner_id,
    })


@login_required(login_url="educators:teacher_login")
def teacher_diary_edit(request, progress_id=None):
    teacher = _active_teacher_for_request(request)
    entry = get_object_or_404(StudentProgress, pk=progress_id, **({} if is_school_admin(request.user) else {"teacher": teacher})) if progress_id else None
    if request.method == "POST":
        form = ProgressForm(request.POST, instance=entry)
        form.fields["learner"].queryset = _teacher_learners(teacher)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.teacher = teacher
            entry.save()
            messages.success(request, "Registro do diário salvo.")
            return redirect("educators:teacher_diary")
    else:
        form = ProgressForm(instance=entry)
        form.fields["learner"].queryset = _teacher_learners(teacher)

    return render(request, "educators/teacher_diary_form.html", {
        "teacher_area": True,
        "form": form,
        "entry": entry,
    })


@login_required(login_url="educators:teacher_login")
def teacher_activity_kanban(request):
    teacher = _active_teacher_for_request(request)
    is_admin_view = is_school_admin(request.user)
    columns = [
        {
            "status": status,
            "label": label,
            "activities": LearningActivity.objects.filter(
                workflow_status=status,
                **({} if is_admin_view else {"teacher": teacher}),
            )
            .select_related("subject")
            .prefetch_related("classrooms", "learners")
            .order_by("due_date", "title"),
        }
        for status, label in LearningActivity.WorkflowStatus.choices
    ]
    return render(
        request,
        "educators/teacher_kanban.html",
        {"columns": columns, "teacher_area": True, "is_admin_view": is_admin_view},
    )


@login_required(login_url="educators:teacher_login")
@require_POST
def update_activity_workflow_status(request, activity_id):
    teacher = _active_teacher_for_request(request)
    activity = get_object_or_404(
        LearningActivity,
        pk=activity_id,
        **({} if is_school_admin(request.user) else {"teacher": teacher}),
    )
    new_status = request.POST.get("status")
    valid_statuses = dict(LearningActivity.WorkflowStatus.choices)
    if new_status not in valid_statuses:
        messages.error(request, "Selecione uma situação válida para a atividade.")
        return redirect("educators:teacher_activity_kanban")

    activity.workflow_status = new_status
    activity.save(update_fields=["workflow_status", "updated_at"])
    messages.success(
        request,
        f'Situação de "{activity.title}" atualizada para {valid_statuses[new_status].lower()}.',
    )
    return redirect("educators:teacher_activity_kanban")


@login_required(login_url="educators:teacher_login")
def virtual_roll_call(request):
    teacher = active_teacher_profile_for(request.user)
    is_admin = is_school_admin(request.user)
    is_director = is_admin
    if teacher is None and not is_director:
        raise PermissionDenied("Esta área é exclusiva para professores e para a direção.")

    if is_director:
        classrooms = Classroom.objects.filter(is_active=True)
    else:
        classrooms = Classroom.objects.filter(is_active=True).filter(
            Q(subject_assignments__teachers=teacher)
            | Q(
                enrollments__learner__teachers=teacher,
                enrollments__status=Enrollment.Status.ACTIVE,
            )
        ).distinct()
    classrooms = classrooms.order_by("name")
    initial = {
        "classroom": classrooms.first(),
        "attendance_date": timezone.localdate(),
    }
    bound_data = request.POST if request.method == "POST" else request.GET or None
    selection_form = AttendanceSelectionForm(
        bound_data,
        classrooms=classrooms,
        initial=initial,
    )

    if selection_form.is_bound:
        selection_is_valid = selection_form.is_valid()
        classroom = (
            selection_form.cleaned_data["classroom"]
            if selection_is_valid
            else None
        )
        attendance_date = (
            selection_form.cleaned_data["attendance_date"]
            if selection_is_valid
            else timezone.localdate()
        )
    else:
        selection_is_valid = True
        classroom = classrooms.first()
        attendance_date = initial["attendance_date"]

    roster = []
    records_by_learner = {}
    mark_form = None
    if selection_is_valid and classroom:
        roster = list(
            Enrollment.objects.filter(
                classroom=classroom,
                status=Enrollment.Status.ACTIVE,
            )
            .select_related("learner")
            .order_by("learner__name")
        )
        records_by_learner = {
            record.learner_id: record
            for record in AttendanceRecord.objects.filter(
                classroom=classroom,
                attendance_date=attendance_date,
            )
        }
        learners = [enrollment.learner for enrollment in roster]
        mark_form = AttendanceMarkForm(
            learners,
            records_by_learner,
            data=request.POST if request.method == "POST" and selection_is_valid else None,
        )

        if request.method == "POST" and mark_form.is_valid():
            with transaction.atomic():
                for learner in learners:
                    defaults = {
                        "status": mark_form.cleaned_data[f"status_{learner.pk}"],
                    }
                    if teacher is not None:
                        defaults["recorded_by"] = teacher
                    AttendanceRecord.objects.update_or_create(
                        classroom=classroom,
                        learner=learner,
                        attendance_date=attendance_date,
                        defaults=defaults,
                    )
            messages.success(request, "Chamada salva para a turma.")
            query = {
                "classroom": classroom.pk,
                "attendance_date": attendance_date.isoformat(),
            }
            if is_director:
                query["mode"] = "director"
            return redirect(
                f"{reverse_lazy('educators:virtual_roll_call')}?{urlencode(query)}"
            )

    attendance_rows = []
    if mark_form:
        for enrollment in roster:
            learner = enrollment.learner
            attendance_rows.append(
                {
                    "learner": learner,
                    "field": mark_form[f"status_{learner.pk}"],
                }
            )

    context = {
        "selection_form": selection_form,
        "classroom": classroom,
        "attendance_date": attendance_date,
        "attendance_rows": attendance_rows,
        "mark_form": mark_form,
        "is_director": is_director,
        "teacher_area": teacher is not None,
        "today": timezone.localdate(),
    }
    if is_director:
        context["admin_active_page"] = "roll_call"
        template_name = "academics/director_roll_call.html"
    else:
        template_name = "educators/virtual_roll_call.html"
    return render(request, template_name, context)

