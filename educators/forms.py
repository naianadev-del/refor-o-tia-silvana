from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.forms import ModelForm

from educators.access import active_teacher_profile_for
from learning_tasks.models import Assessment, LearningActivity
from learners.models import Learner
from school_data.models import SupportNeed
from school_services.models import ScheduleEvent, StudentProgress
from user_accounts.access import is_school_admin


class TeacherAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "E-mail"
        self.fields["username"].widget.attrs.update(
            {"autocomplete": "email", "placeholder": "seu@email.com"}
        )
        self.fields["password"].label = "Senha"

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if active_teacher_profile_for(user) is None and not is_school_admin(user):
            raise forms.ValidationError(
                "Esta área é exclusiva para professores e administradores com "
                "perfil de professor ativo.",
                code="teacher_access_required",
            )


class LearnerForm(ModelForm):
    guardian_name = forms.CharField(label="Nome do responsável", max_length=150, required=False)
    guardian_phone = forms.CharField(label="Telefone do responsável", max_length=20, required=False)
    guardian_email = forms.EmailField(label="E-mail do responsável", required=False)
    guardian_address = forms.CharField(
        label="Endereço completo do responsável",
        widget=forms.Textarea,
        required=False,
    )
    relationship = forms.CharField(label="Parentesco", max_length=50, required=False)

    class Meta:
        model = Learner
        fields = [
            "name",
            "photo",
            "birth_date",
            "level",
            "school",
            "grade",
            "classroom",
            "support_needs",
            "support_needs_notes",
            "status",
        ]
        widgets = {
            "birth_date": forms.DateInput(attrs={"type": "date"}),
            "support_needs": forms.CheckboxSelectMultiple(),
            "support_needs_notes": forms.Textarea,
        }

    def __init__(self, *args, guardian=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["support_needs"].queryset = SupportNeed.objects.filter(
            is_active=True
        )
        if guardian:
            self.fields["guardian_name"].initial = guardian.name
            self.fields["guardian_phone"].initial = guardian.phone
            self.fields["guardian_email"].initial = guardian.email
            self.fields["guardian_address"].initial = guardian.address
            link = getattr(guardian, "_teacher_link", None)
            if link:
                self.fields["relationship"].initial = link.relationship


class LessonForm(ModelForm):
    class Meta:
        model = ScheduleEvent
        fields = ["title", "subject", "starts_at", "ends_at", "classroom", "learners", "location", "content", "description"]
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "learners": forms.CheckboxSelectMultiple(),
        }

    def clean(self):
        cleaned = super().clean()
        starts_at = cleaned.get("starts_at")
        ends_at = cleaned.get("ends_at")
        if starts_at and ends_at and ends_at < starts_at:
            raise ValidationError("O término da aula não pode ser anterior ao início.")
        return cleaned


class TeacherActivityForm(ModelForm):
    class Meta:
        model = LearningActivity
        fields = ["title", "subject", "description", "instructions", "due_date", "workflow_status", "classrooms", "learners", "attachment"]
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "classrooms": forms.CheckboxSelectMultiple(),
            "learners": forms.CheckboxSelectMultiple(),
        }


class AssessmentForm(ModelForm):
    class Meta:
        model = Assessment
        fields = ["title", "subject", "description", "classroom", "learners", "assessment_date", "maximum_score", "attachment"]
        widgets = {
            "assessment_date": forms.DateInput(attrs={"type": "date"}),
            "learners": forms.CheckboxSelectMultiple(),
        }


class ProgressForm(ModelForm):
    class Meta:
        model = StudentProgress
        fields = ["learner", "recorded_on", "reading", "writing", "mathematics", "reading_score", "writing_score", "mathematics_score", "difficulties", "achievements", "observations", "visible_to_guardian"]
        widgets = {
            "recorded_on": forms.DateInput(attrs={"type": "date"}),
        }
