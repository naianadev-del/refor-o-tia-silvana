from django.conf import settings
from django.db import models


class LearningActivity(models.Model):
    class WorkflowStatus(models.TextChoices):
        PENDING = "PENDING", "Pendente"
        IN_PROGRESS = "IN_PROGRESS", "Em andamento"
        COMPLETED = "COMPLETED", "Concluída"

    title = models.CharField("título", max_length=150)
    description = models.TextField("descrição")
    teacher = models.ForeignKey(
        "educators.TeacherProfile",
        on_delete=models.PROTECT,
        related_name="activities",
    )
    subject = models.ForeignKey(
        "school_data.Subject",
        on_delete=models.PROTECT,
        related_name="activities",
    )
    classrooms = models.ManyToManyField(
        "school_data.Classroom",
        related_name="activities",
        blank=True,
    )
    learners = models.ManyToManyField(
        "learners.Learner",
        related_name="activities",
        blank=True,
    )
    due_date = models.DateField("prazo de entrega", blank=True, null=True)
    workflow_status = models.CharField(
        "situação da atividade",
        max_length=12,
        choices=WorkflowStatus.choices,
        default=WorkflowStatus.PENDING,
    )
    attachment = models.FileField(
        "anexo",
        upload_to="learning_tasks/activities/",
        blank=True,
        null=True,
    )
    instructions = models.TextField("orientações", blank=True)
    is_shared = models.BooleanField("compartilhada", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Atividade"
        verbose_name_plural = "Atividades"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class ActivityProgress(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pendente"
        IN_PROGRESS = "IN_PROGRESS", "Em andamento"
        COMPLETED = "COMPLETED", "Concluída"

    activity = models.ForeignKey(
        LearningActivity,
        on_delete=models.CASCADE,
        related_name="progress_records",
    )
    learner = models.ForeignKey(
        "learners.Learner",
        on_delete=models.PROTECT,
        related_name="activity_progress",
    )
    status = models.CharField(
        "situação",
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
    )
    completed_at = models.DateTimeField(
        "data de conclusão",
        blank=True,
        null=True,
    )
    student_notes = models.TextField("observações", blank=True)
    attachment = models.FileField(
        "arquivo enviado",
        upload_to="learning_tasks/submissions/",
        blank=True,
        null=True,
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Acompanhamento de atividade"
        verbose_name_plural = "Acompanhamentos de atividades"
        constraints = [
            models.UniqueConstraint(
                fields=["activity", "learner"],
                name="unique_activity_learner",
            )
        ]

    def __str__(self):
        return f"{self.activity} - {self.learner}"


class GuardianActivitySubmission(models.Model):
    guardian = models.ForeignKey(
        "learners.Guardian",
        on_delete=models.PROTECT,
        related_name="activity_submissions",
        verbose_name="responsável",
    )
    learner = models.ForeignKey(
        "learners.Learner",
        on_delete=models.PROTECT,
        related_name="guardian_activity_submissions",
        verbose_name="aluno",
    )
    title = models.CharField("título", max_length=150)
    description = models.TextField("descrição")
    activity_date = models.DateField("data da atividade")
    attachment = models.FileField(
        "anexo",
        upload_to="learning_tasks/guardian_submissions/",
        blank=True,
    )
    submitted_at = models.DateTimeField("enviada em", auto_now_add=True)

    class Meta:
        verbose_name = "Atividade informada por responsável"
        verbose_name_plural = "Atividades informadas por responsáveis"
        ordering = ["activity_date", "title"]

    def __str__(self):
        return f"{self.title} - {self.learner}"


class Assessment(models.Model):
    title = models.CharField("título da avaliação", max_length=150)
    description = models.TextField("descrição", blank=True)
    teacher = models.ForeignKey(
        "educators.TeacherProfile",
        on_delete=models.PROTECT,
        related_name="assessments",
    )
    subject = models.ForeignKey(
        "school_data.Subject",
        on_delete=models.PROTECT,
        related_name="assessments",
    )
    classroom = models.ForeignKey(
        "school_data.Classroom",
        on_delete=models.PROTECT,
        related_name="assessments",
        blank=True,
        null=True,
    )
    learners = models.ManyToManyField(
        "learners.Learner",
        related_name="assessments",
        blank=True,
    )
    assessment_date = models.DateField("data da avaliação")
    maximum_score = models.DecimalField(
        "pontuação máxima",
        max_digits=7,
        decimal_places=2,
        default=10,
    )
    attachment = models.FileField(
        "material da avaliação",
        upload_to="learning_tasks/assessments/",
        blank=True,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Avaliação"
        verbose_name_plural = "Avaliações"
        ordering = ["-assessment_date"]

    def __str__(self):
        return self.title


class AssessmentResult(models.Model):
    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name="results",
    )
    learner = models.ForeignKey(
        "learners.Learner",
        on_delete=models.PROTECT,
        related_name="assessment_results",
    )
    score = models.DecimalField(
        "pontuação obtida",
        max_digits=7,
        decimal_places=2,
    )
    feedback = models.TextField("observações do professor", blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_assessment_results",
    )
    recorded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Resultado de avaliação"
        verbose_name_plural = "Resultados de avaliações"
        constraints = [
            models.UniqueConstraint(
                fields=["assessment", "learner"],
                name="unique_assessment_learner",
            )
        ]

    def __str__(self):
        return f"{self.learner} - {self.assessment}: {self.score}"
