from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.utils import timezone

from academics.models import AttendanceRecord
from school_data.models import Classroom


class OwnerAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "E-mail"
        self.fields["username"].widget.attrs.update(
            {"autocomplete": "email", "placeholder": "seu@email.com"}
        )
        self.fields["password"].label = "Senha"

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_staff or not user.is_superuser:
            raise ValidationError(
                "Esta área é restrita à administração da escola.",
                code="superuser_required",
            )


class AttendanceSelectionForm(forms.Form):
    classroom = forms.ModelChoiceField(
        queryset=Classroom.objects.none(),
        label="Turma",
        required=False,
        empty_label="Selecione uma turma",
    )
    attendance_date = forms.DateField(
        label="Data",
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )

    def __init__(self, *args, classrooms, **kwargs):
        initial = kwargs.setdefault("initial", {})
        initial.setdefault("attendance_date", timezone.localdate())
        super().__init__(*args, **kwargs)
        self.fields["classroom"].queryset = classrooms


class AttendanceMarkForm(forms.Form):
    def __init__(self, learners, existing_records, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for learner in learners:
            record = existing_records.get(learner.pk)
            self.fields[f"status_{learner.pk}"] = forms.ChoiceField(
                label=learner.name,
                choices=AttendanceRecord.Status.choices,
                initial=record.status if record else AttendanceRecord.Status.PRESENT,
            )


class AttendanceOverviewFilterForm(forms.Form):
    attendance_date = forms.DateField(
        label="Data",
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )
    classroom = forms.ModelChoiceField(
        queryset=Classroom.objects.all(),
        label="Turma",
        required=False,
        empty_label="Todas as turmas",
    )

    def __init__(self, *args, **kwargs):
        initial = kwargs.setdefault("initial", {})
        initial.setdefault("attendance_date", timezone.localdate())
        super().__init__(*args, **kwargs)
