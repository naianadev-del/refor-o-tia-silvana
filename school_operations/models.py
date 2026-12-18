from django.conf import settings
from django.db import models
from django.utils import timezone

from school_data.models import SchoolGrade


class AuthorizedPickup(models.Model):
    learner = models.ForeignKey("learners.Learner", on_delete=models.CASCADE, related_name="authorized_pickups", verbose_name="aluno")
    guardian = models.ForeignKey("learners.Guardian", on_delete=models.PROTECT, related_name="pickup_authorizations", verbose_name="responsável que autorizou")
    full_name = models.CharField("nome da pessoa autorizada", max_length=150)
    relationship = models.CharField("parentesco", max_length=60)
    phone = models.CharField("telefone", max_length=20, blank=True)
    document_number = models.CharField("documento de identificação", max_length=40, blank=True)
    notes = models.TextField("observações", blank=True)
    active = models.BooleanField("autorização ativa", default=True)
    created_at = models.DateTimeField("cadastrada em", auto_now_add=True)
    def clean(self):
        from django.core.exceptions import ValidationError
        super().clean()
        if self.learner_id and self.guardian_id and not self.guardian.students.filter(pk=self.learner_id).exists():
            raise ValidationError("O responsável precisa estar vinculado ao aluno selecionado.")
    class Meta:
        verbose_name = "Autorização de saída"
        verbose_name_plural = "Autorizações de saída"
        ordering = ["learner__name", "full_name"]
    def __str__(self): return f"{self.full_name} · {self.learner}"


class MeetingRequest(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Solicitada"
        CONFIRMED = "CONFIRMED", "Confirmada"
        COMPLETED = "COMPLETED", "Concluída"
        CANCELLED = "CANCELLED", "Cancelada"
    learner = models.ForeignKey("learners.Learner", on_delete=models.CASCADE, related_name="meeting_requests", verbose_name="aluno")
    guardian = models.ForeignKey("learners.Guardian", on_delete=models.CASCADE, related_name="meeting_requests", verbose_name="responsável")
    requested_date = models.DateField("data desejada")
    requested_time = models.TimeField("horário desejado", blank=True, null=True)
    reason = models.TextField("motivo da reunião")
    status = models.CharField("situação", max_length=12, choices=Status.choices, default=Status.REQUESTED)
    teacher_response = models.TextField("resposta da professora", blank=True)
    created_at = models.DateTimeField("solicitada em", auto_now_add=True)
    def clean(self):
        from django.core.exceptions import ValidationError
        super().clean()
        if self.learner_id and self.guardian_id and not self.guardian.students.filter(pk=self.learner_id).exists():
            raise ValidationError("O responsável precisa estar vinculado ao aluno selecionado.")
    class Meta:
        verbose_name = "Solicitação de reunião"
        verbose_name_plural = "Solicitações de reunião"
        ordering = ["-created_at"]
    def __str__(self): return f"{self.learner} · {self.requested_date}"


class ActivityAuthorization(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Aguardando autorização"
        AUTHORIZED = "AUTHORIZED", "Autorizada"
        DENIED = "DENIED", "Não autorizada"
    learner = models.ForeignKey("learners.Learner", on_delete=models.CASCADE, related_name="activity_authorizations", verbose_name="aluno")
    guardian = models.ForeignKey("learners.Guardian", on_delete=models.CASCADE, related_name="activity_authorizations", verbose_name="responsável")
    activity_name = models.CharField("atividade", max_length=160)
    description = models.TextField("descrição", blank=True)
    event_date = models.DateField("data da atividade", blank=True, null=True)
    status = models.CharField("situação", max_length=12, choices=Status.choices, default=Status.PENDING)
    guardian_name = models.CharField("nome de quem autorizou", max_length=150, blank=True)
    authorized_at = models.DateTimeField("data da autorização", blank=True, null=True)
    created_at = models.DateTimeField("criada em", auto_now_add=True)
    def clean(self):
        from django.core.exceptions import ValidationError
        super().clean()
        if self.learner_id and self.guardian_id and not self.guardian.students.filter(pk=self.learner_id).exists():
            raise ValidationError("O responsável precisa estar vinculado ao aluno selecionado.")
    class Meta:
        verbose_name = "Autorização de atividade"
        verbose_name_plural = "Autorizações de atividades"
        ordering = ["-created_at"]
    def __str__(self): return f"{self.activity_name} · {self.learner}"


class MonthlySummary(models.Model):
    learner = models.ForeignKey("learners.Learner", on_delete=models.CASCADE, related_name="monthly_summaries", verbose_name="aluno")
    guardian = models.ForeignKey("learners.Guardian", on_delete=models.PROTECT, related_name="monthly_summaries", verbose_name="responsável")
    year = models.PositiveSmallIntegerField("ano")
    month = models.PositiveSmallIntegerField("mês")
    attendance_percent = models.DecimalField("frequência (%)", max_digits=5, decimal_places=2, default=0)
    activities_completed = models.PositiveIntegerField("atividades realizadas", default=0)
    subjects_studied = models.TextField("conteúdos estudados", blank=True)
    progress_notes = models.TextField("evolução pedagógica", blank=True)
    teacher_comments = models.TextField("comentários da professora", blank=True)
    published = models.BooleanField("visível ao responsável", default=False)
    created_at = models.DateTimeField("criado em", auto_now_add=True)
    def clean(self):
        from django.core.exceptions import ValidationError
        super().clean()
        if self.learner_id and self.guardian_id and not self.guardian.students.filter(pk=self.learner_id).exists():
            raise ValidationError("O responsável precisa estar vinculado ao aluno selecionado.")
        if self.month and not 1 <= self.month <= 12:
            raise ValidationError({"month": "Informe um mês entre 1 e 12."})
    class Meta:
        verbose_name = "Resumo mensal do aluno"
        verbose_name_plural = "Resumos mensais"
        ordering = ["-year", "-month", "learner__name"]
        constraints = [models.UniqueConstraint(fields=["learner", "year", "month"], name="unique_monthly_summary_learner")]
    def __str__(self): return f"{self.learner} · {self.month:02d}/{self.year}"


class PreEnrollmentRequest(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "RECEIVED", "Recebida"
        UNDER_REVIEW = "UNDER_REVIEW", "Em análise"
        APPROVED = "APPROVED", "Aprovada"
        REJECTED = "REJECTED", "Não aprovada"
    class PaymentMethod(models.TextChoices):
        PIX = "PIX", "PIX"
        CASH = "CASH", "Dinheiro"
        CARD = "CARD", "Cartão"
        BANK_TRANSFER = "BANK_TRANSFER", "Transferência bancária"
        BOLETO = "BOLETO", "Boleto"
        TO_BE_DEFINED = "TO_BE_DEFINED", "A combinar"
    student_name = models.CharField("nome do aluno", max_length=150)
    birth_date = models.DateField("data de nascimento", blank=True, null=True)
    grade = models.CharField(
        "ano escolar",
        max_length=60,
        choices=SchoolGrade.choices,
        blank=True,
    )
    school = models.ForeignKey(
        "school_data.School",
        on_delete=models.PROTECT,
        related_name="pre_enrollment_requests",
        verbose_name="colégio cadastrado",
        blank=True,
        null=True,
    )
    other_school = models.CharField("outro colégio", max_length=150, blank=True)
    support_needs = models.ManyToManyField(
        "school_data.SupportNeed",
        related_name="pre_enrollment_requests",
        blank=True,
        verbose_name="deficiência/necessidades de apoio",
    )
    support_needs_notes = models.TextField(
        "detalhes/observações sobre necessidades de apoio",
        blank=True,
    )
    guardian_name = models.CharField("nome do responsável", max_length=150)
    guardian_address = models.TextField(
        "endereço completo do responsável",
        blank=True,
    )
    phone = models.CharField("telefone", max_length=20)
    email = models.EmailField("e-mail", blank=True)
    financial_responsible_name = models.CharField(
        "nome do responsável financeiro",
        max_length=150,
        blank=True,
    )
    financial_responsible_relationship = models.CharField(
        "grau de parentesco com o aluno",
        max_length=80,
        blank=True,
    )
    payment_method = models.CharField(
        "forma de pagamento",
        max_length=20,
        choices=PaymentMethod.choices,
        blank=True,
    )
    desired_shift = models.CharField("turno desejado", max_length=30, blank=True)
    notes = models.TextField("observações", blank=True)
    privacy_consent = models.BooleanField("responsável declara ciência do uso dos dados", default=False)
    status = models.CharField("situação", max_length=14, choices=Status.choices, default=Status.RECEIVED)
    created_at = models.DateTimeField("recebida em", auto_now_add=True)
    class Meta:
        verbose_name = "Pré-matrícula online"
        verbose_name_plural = "Pré-matrículas online"
        ordering = ["-created_at"]
    def __str__(self): return f"{self.student_name} · {self.guardian_name}"


class WaitingListEntry(models.Model):
    class Status(models.TextChoices):
        WAITING = "WAITING", "Aguardando"
        CONTACTED = "CONTACTED", "Responsável contatado"
        OFFERED = "OFFERED", "Vaga oferecida"
        ENROLLED = "ENROLLED", "Matriculado"
        CLOSED = "CLOSED", "Encerrado"
    student_name = models.CharField("nome do aluno", max_length=150)
    grade = models.CharField("série/ano", max_length=60, blank=True)
    desired_shift = models.CharField("turno desejado", max_length=30, blank=True)
    guardian_name = models.CharField("responsável", max_length=150)
    phone = models.CharField("telefone", max_length=20)
    registered_on = models.DateField("data de inscrição", default=timezone.localdate)
    status = models.CharField("situação", max_length=12, choices=Status.choices, default=Status.WAITING)
    notes = models.TextField("observações", blank=True)
    class Meta:
        verbose_name = "Lista de espera"
        verbose_name_plural = "Lista de espera"
        ordering = ["registered_on", "id"]
    def __str__(self): return f"{self.student_name} · {self.get_status_display()}"


class SchoolMaterial(models.Model):
    name = models.CharField("material", max_length=140, unique=True)
    category = models.CharField("categoria", max_length=80, blank=True)
    quantity = models.PositiveIntegerField("quantidade disponível", default=0)
    unit = models.CharField("unidade", max_length=30, default="unidade")
    minimum_stock = models.PositiveIntegerField("estoque mínimo", default=0)
    location = models.CharField("local de armazenamento", max_length=100, blank=True)
    notes = models.TextField("observações", blank=True)
    updated_at = models.DateTimeField("atualizado em", auto_now=True)
    class Meta:
        verbose_name = "Material escolar"
        verbose_name_plural = "Estoque de materiais"
        ordering = ["name"]
    def __str__(self): return f"{self.name} ({self.quantity} {self.unit})"
    @property
    def low_stock(self): return self.quantity <= self.minimum_stock


class MaterialMovement(models.Model):
    class Kind(models.TextChoices):
        ENTRY = "ENTRY", "Entrada"
        EXIT = "EXIT", "Saída"
    material = models.ForeignKey(SchoolMaterial, on_delete=models.PROTECT, related_name="movements", verbose_name="material")
    kind = models.CharField("movimentação", max_length=5, choices=Kind.choices)
    quantity = models.PositiveIntegerField("quantidade")
    reason = models.CharField("motivo", max_length=180, blank=True)
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="registrado por")
    created_at = models.DateTimeField("data", auto_now_add=True)
    def clean(self):
        from django.core.exceptions import ValidationError
        super().clean()
        if self.quantity <= 0:
            raise ValidationError({"quantity": "A quantidade precisa ser maior que zero."})
        if self.kind == self.Kind.EXIT and self.material_id and self.quantity > self.material.quantity:
            raise ValidationError({"quantity": "A saída não pode ser maior que o estoque disponível."})
    class Meta:
        verbose_name = "Movimentação de material"
        verbose_name_plural = "Movimentações de materiais"
        ordering = ["-created_at"]
    def __str__(self): return f"{self.get_kind_display()} · {self.material} · {self.quantity}"


class PaymentReceipt(models.Model):
    financial_entry = models.OneToOneField("school_services.FinancialEntry", on_delete=models.PROTECT, related_name="receipt", verbose_name="lançamento financeiro")
    receipt_number = models.CharField("número do recibo", max_length=40, unique=True)
    issued_on = models.DateField("emitido em", default=timezone.localdate)
    payer_name = models.CharField("pagador", max_length=150)
    description = models.CharField("descrição", max_length=180)
    notes = models.TextField("observações", blank=True)
    created_at = models.DateTimeField("criado em", auto_now_add=True)
    class Meta:
        verbose_name = "Recibo de pagamento"
        verbose_name_plural = "Recibos de pagamento"
        ordering = ["-issued_on"]
    def __str__(self): return f"Recibo {self.receipt_number}"


class AuditEvent(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="usuário")
    action = models.CharField("ação", max_length=100)
    object_type = models.CharField("tipo de registro", max_length=100)
    object_id = models.CharField("identificador", max_length=80, blank=True)
    object_label = models.CharField("registro", max_length=200, blank=True)
    details = models.JSONField("detalhes", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("endereço IP", blank=True, null=True)
    created_at = models.DateTimeField("data e hora", auto_now_add=True)
    class Meta:
        verbose_name = "Histórico de alteração"
        verbose_name_plural = "Histórico de alterações"
        ordering = ["-created_at"]
    def __str__(self): return f"{self.action} · {self.object_label or self.object_type}"


class DeletedRecord(models.Model):
    original_app = models.CharField("aplicativo original", max_length=100)
    original_model = models.CharField("modelo original", max_length=100)
    original_id = models.CharField("ID original", max_length=80)
    object_label = models.CharField("registro excluído", max_length=200)
    snapshot = models.JSONField("cópia dos dados", default=dict)
    deleted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="excluído por")
    deleted_at = models.DateTimeField("excluído em", auto_now_add=True)
    restored = models.BooleanField("restaurado", default=False)
    notes = models.TextField("observações", blank=True)
    class Meta:
        verbose_name = "Registro na lixeira"
        verbose_name_plural = "Lixeira inteligente"
        ordering = ["-deleted_at"]
    def __str__(self): return self.object_label
