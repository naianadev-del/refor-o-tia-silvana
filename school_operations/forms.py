from django import forms
from school_data.models import School, SupportNeed
from .models import ActivityAuthorization, MeetingRequest, PreEnrollmentRequest

class MeetingRequestForm(forms.ModelForm):
    class Meta:
        model = MeetingRequest
        fields = ("learner", "requested_date", "requested_time", "reason")
        widgets = {
            "requested_date": forms.DateInput(attrs={"type": "date"}),
            "requested_time": forms.TimeInput(attrs={"type": "time"}),
            "reason": forms.Textarea(attrs={"rows": 3}),
        }

class ActivityAuthorizationForm(forms.ModelForm):
    class Meta:
        model = ActivityAuthorization
        fields = ("learner", "activity_name", "description", "event_date", "status")
        widgets = {"event_date": forms.DateInput(attrs={"type": "date"})}
        labels = {"status": "Sua resposta"}
        help_texts = {"status": "Selecione se autoriza ou não a participação do aluno."}

class PreEnrollmentForm(forms.ModelForm):
    financial_responsible_name = forms.CharField(
        label="Nome do responsável financeiro",
        max_length=150,
        required=True,
    )
    financial_responsible_relationship = forms.CharField(
        label="Grau de parentesco com o aluno",
        max_length=80,
        required=True,
        widget=forms.TextInput(attrs={"placeholder": "Ex.: mãe, pai, avó"}),
    )
    payment_method = forms.ChoiceField(
        label="Forma de pagamento",
        choices=PreEnrollmentRequest.PaymentMethod.choices,
        required=True,
        help_text="A secretaria confirmará as opções disponíveis.",
    )
    desired_shift = forms.ChoiceField(
        choices=(
            ("", "Sem preferência"),
            ("Manhã", "Manhã"),
            ("Tarde", "Tarde"),
        ),
        required=False,
        label="Turno desejado",
    )
    privacy_consent = forms.BooleanField(
        required=True,
        label=(
            "Declaro que sou responsável pelo aluno e autorizo o uso dos dados "
            "informados para contato e análise da pré-matrícula. As informações "
            "sobre necessidades de apoio, quando fornecidas, serão acessadas "
            "somente pela equipe autorizada."
        ),
    )

    class Meta:
        model = PreEnrollmentRequest
        fields = (
            "student_name",
            "birth_date",
            "grade",
            "school",
            "other_school",
            "support_needs",
            "support_needs_notes",
            "guardian_name",
            "guardian_address",
            "phone",
            "email",
            "financial_responsible_name",
            "financial_responsible_relationship",
            "payment_method",
            "desired_shift",
            "notes",
            "privacy_consent",
        )
        widgets = {
            "birth_date": forms.DateInput(attrs={"type": "date"}),
            "support_needs": forms.CheckboxSelectMultiple(),
            "support_needs_notes": forms.Textarea(attrs={"rows": 3}),
            "guardian_address": forms.Textarea(attrs={"rows": 3}),
            "financial_responsible_name": forms.TextInput(
                attrs={"autocomplete": "name"}
            ),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }
        help_texts = {
            "school": "Selecione o colégio se ele já estiver cadastrado.",
            "other_school": "Use este campo se o colégio não aparecer na lista.",
            "support_needs": (
                "Opcional. Marque as opções aplicáveis; não inclua laudos "
                "ou detalhes médicos desnecessários."
            ),
            "support_needs_notes": (
                "Opcional. Use para explicar uma necessidade marcada como "
                "Outra ou uma adaptação necessária."
            ),
            "financial_responsible_name": (
                "Informe quem ficará responsável pelos pagamentos."
            ),
            "financial_responsible_relationship": (
                "Informe o parentesco dessa pessoa com o aluno."
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["school"].queryset = School.objects.filter(
            is_active=True
        ).order_by("name")
        self.fields["support_needs"].queryset = SupportNeed.objects.filter(
            is_active=True
        ).order_by("sort_order", "name")
