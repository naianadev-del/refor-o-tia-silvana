from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from learners.models import Guardian, Learner
from user_accounts.access import is_school_admin
from .forms import ActivityAuthorizationForm, MeetingRequestForm, PreEnrollmentForm
from .models import ActivityAuthorization, MeetingRequest, MonthlySummary

@login_required(login_url="user_accounts:guardian_login")
@require_http_methods(["GET", "POST"])
def family_requests(request):
    is_admin_view = is_school_admin(request.user)
    if not is_admin_view and request.user.role != "GUARDIAN":
        raise PermissionDenied("Área exclusiva para responsáveis.")
    guardian = None if is_admin_view else Guardian.objects.filter(user=request.user).first()
    if guardian is None and not is_admin_view:
        raise PermissionDenied("Não existe cadastro de responsável vinculado a esta conta.")
    children = (
        Learner.objects.all().order_by("name")
        if is_admin_view
        else guardian.students.all().order_by("name")
    )
    meeting_form = MeetingRequestForm()
    activity_form = ActivityAuthorizationForm()
    meeting_form.fields["learner"].queryset = children
    activity_form.fields["learner"].queryset = children
    if request.method == "POST":
        if is_admin_view:
            raise PermissionDenied("A administração consulta as solicitações; respostas são registradas pela família.")
        kind = request.POST.get("kind")
        if kind == "meeting":
            meeting_form = MeetingRequestForm(request.POST)
            meeting_form.fields["learner"].queryset = children
            if meeting_form.is_valid():
                item = meeting_form.save(commit=False)
                item.guardian = guardian
                item.save()
                messages.success(request, "Solicitação de reunião enviada à equipe.")
                return redirect("school_operations:family_requests")
        elif kind == "activity":
            activity_form = ActivityAuthorizationForm(request.POST)
            activity_form.fields["learner"].queryset = children
            if activity_form.is_valid():
                item = activity_form.save(commit=False)
                item.guardian = guardian
                item.guardian_name = guardian.name
                if item.status == ActivityAuthorization.Status.AUTHORIZED:
                    item.authorized_at = timezone.now()
                item.save()
                messages.success(request, "Resposta de autorização registrada para conferência da equipe.")
                return redirect("school_operations:family_requests")
    return render(request, "school_operations/family_requests.html", {
        "guardian": guardian,
        "meeting_form": meeting_form,
        "activity_form": activity_form,
        "is_admin_view": is_admin_view,
        "meetings": MeetingRequest.objects.select_related("learner", "guardian") if is_admin_view else MeetingRequest.objects.filter(guardian=guardian).select_related("learner"),
        "authorizations": ActivityAuthorization.objects.select_related("learner", "guardian") if is_admin_view else ActivityAuthorization.objects.filter(guardian=guardian).select_related("learner"),
        "summaries": MonthlySummary.objects.all() if is_admin_view else MonthlySummary.objects.filter(guardian=guardian, published=True).select_related("learner"),
    })

@require_http_methods(["GET", "POST"])
def pre_enrollment(request):
    form = PreEnrollmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Pré-matrícula enviada. A equipe entrará em contato para informar os próximos passos.")
        return redirect("school_operations:pre_enrollment")
    return render(request, "school_operations/pre_enrollment.html", {"form": form})
