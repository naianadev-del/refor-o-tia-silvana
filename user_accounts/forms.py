from django import forms
from django.contrib.auth.forms import AuthenticationForm

from learning_tasks.models import GuardianActivitySubmission
from learners.models import Guardian
from user_accounts.access import is_school_admin


class GuardianAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "E-mail"
        self.fields["username"].widget.attrs.update(
            {"autocomplete": "email", "placeholder": "seu@email.com"}
        )
        self.fields["password"].label = "Senha"

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if is_school_admin(user):
            return
        if (
            user.role != "GUARDIAN"
            or not user.is_active
            or not hasattr(user, "guardian_profile")
        ):
            raise forms.ValidationError(
                "Esta área é exclusiva para responsáveis com acesso cadastrado.",
                code="guardian_access_required",
            )


class GuardianActivitySubmissionForm(forms.ModelForm):
    class Meta:
        model = GuardianActivitySubmission
        fields = ("learner", "title", "description", "activity_date", "attachment")
        widgets = {
            "activity_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, guardian: Guardian, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["learner"].queryset = guardian.students.all()
        self.fields["learner"].label = "Filho(a)"
        self.fields["learner"].empty_label = "Selecione seu filho"

    def clean_title(self):
        return self.cleaned_data["title"].strip()

    def clean_description(self):
        return self.cleaned_data["description"].strip()
