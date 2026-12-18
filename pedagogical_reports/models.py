
from django.conf import settings
from django.db import models


class PedagogicalReport(models.Model):

    class Period(models.TextChoices):
        WEEKLY = "WEEKLY", "Semanal"
        BIWEEKLY = "BIWEEKLY", "Quinzenal"
        MONTHLY = "MONTHLY", "Mensal"
        BIMONTHLY = "BIMONTHLY", "Bimestral"
        OTHER = "OTHER", "Outro"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Rascunho"
        SENT = "SENT", "Enviado"
        VIEWED = "VIEWED", "Visualizado"
        UNDER_REVIEW = "UNDER_REVIEW", "Em análise"
        CORRECTION = "CORRECTION", "Correção solicitada"
        RESPONDED = "RESPONDED", "Respondido"
        ARCHIVED = "ARCHIVED", "Arquivado"

    learner = models.ForeignKey(
        "learners.Learner",
        on_delete=models.PROTECT,
        related_name="pedagogical_reports"
    )

    teacher = models.ForeignKey(
        "educators.TeacherProfile",
        on_delete=models.PROTECT,
        related_name="pedagogical_reports"
    )

    subject = models.ForeignKey(
        "school_data.Subject",
        on_delete=models.PROTECT,
        related_name="pedagogical_reports"
    )

    period = models.CharField(
        "período de acompanhamento",
        max_length=12,
        choices=Period.choices,
        default=Period.MONTHLY
    )

    start_date = models.DateField("início do período")
    end_date = models.DateField("fim do período")

    behavioral_progress = models.TextField(
        "avanço comportamental",
        blank=True
    )

    observed_progress = models.TextField(
        "avanços observados"
    )

    points_to_strengthen = models.TextField(
        "pontos a fortalecer"
    )

    interventions = models.TextField(
        "intervenções realizadas",
        blank=True
    )

    observations = models.TextField(
        "observações e recomendações",
        blank=True
    )

    attachment = models.FileField(
        "anexo",
        upload_to="pedagogical_reports/",
        blank=True,
        null=True
    )

    status = models.CharField(
        "situação",
        max_length=15,
        choices=Status.choices,
        default=Status.DRAFT
    )

    director_response = models.TextField(
        "resposta da diretora",
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    sent_at = models.DateTimeField(blank=True, null=True)
    def clean(self):
        super().clean()

        if self.start_date and self.end_date:
            if self.end_date < self.start_date:
                from django.core.exceptions import ValidationError

                raise ValidationError({
                    "end_date": "A data final não pode ser anterior à data inicial."
                })
    class Meta:
        verbose_name = "Relatório pedagógico"
        verbose_name_plural = "Relatórios pedagógicos"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Relatório de {self.learner} - {self.teacher}"


class ReportHistory(models.Model):

    report = models.ForeignKey(
        PedagogicalReport,
        on_delete=models.CASCADE,
        related_name="history"
    )

    previous_status = models.CharField(
        "situação anterior",
        max_length=15,
        blank=True
    )

    new_status = models.CharField(
        "nova situação",
        max_length=15,
        choices=PedagogicalReport.Status.choices
    )

    comment = models.TextField(
        "comentário ou observação",
        blank=True
    )

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Histórico de relatório"
        verbose_name_plural = "Históricos de relatórios"
        ordering = ["-changed_at"]

    def __str__(self):
        return f"{self.report} - {self.get_new_status_display()}"

