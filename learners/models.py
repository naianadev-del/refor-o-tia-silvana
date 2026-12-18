import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from school_data.models import SchoolGrade


class Guardian(models.Model):
    name = models.CharField("nome completo", max_length=150)
    phone = models.CharField("telefone", max_length=20)
    email = models.EmailField("e-mail", blank=True)
    address = models.TextField("endereço completo", blank=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="guardian_profile",
        verbose_name="conta de acesso",
        blank=True,
        null=True,
        help_text="Conta com perfil Responsável criada pela equipe.",
    )
    notes = models.TextField("observações", blank=True)

    students = models.ManyToManyField(
        "Learner",
        through="LearnerGuardian",
        related_name="guardians",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        super().clean()
        if self.user and self.user.role != "GUARDIAN":
            raise ValidationError(
                {"user": "A conta vinculada precisa ter o perfil Responsável."}
            )

    class Meta:
        verbose_name = "Responsável"
        verbose_name_plural = "Responsáveis"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Learner(models.Model):
    class Level(models.TextChoices):
        EARLY = "EARLY", "Educação infantil"
        ELEMENTARY_I = "ELEMENTARY_I", "Ensino fundamental I"
        ELEMENTARY_II = "ELEMENTARY_II", "Ensino fundamental II"
        HIGH = "HIGH", "Ensino médio"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Ativo"
        INACTIVE = "INACTIVE", "Inativo"
        TRANSFERRED = "TRANSFERRED", "Transferido"

    code = models.CharField(
        "código do aluno",
        max_length=20,
        unique=True,
        blank=True,
    )
    name = models.CharField("nome completo", max_length=150)
    photo = models.ImageField(
        "foto",
        upload_to="learners/",
        blank=True,
        null=True,
    )
    birth_date = models.DateField(
        "data de nascimento",
        blank=True,
        null=True,
    )
    level = models.CharField(
        "nível de ensino",
        max_length=20,
        choices=Level.choices,
    )
    school = models.ForeignKey(
        "school_data.School",
        on_delete=models.PROTECT,
        related_name="learners",
        verbose_name="colégio",
        blank=True,
        null=True,
    )
    support_needs = models.ManyToManyField(
        "school_data.SupportNeed",
        related_name="learners",
        blank=True,
        verbose_name="deficiência/necessidades de apoio",
    )
    support_needs_notes = models.TextField(
        "detalhes/observações sobre necessidades de apoio",
        blank=True,
    )
    grade = models.CharField(
        "ano escolar",
        max_length=50,
        choices=SchoolGrade.choices,
        blank=True,
    )
    classroom = models.CharField("turma", max_length=50, blank=True)

    teachers = models.ManyToManyField(
        "educators.TeacherProfile",
        related_name="learners",
        blank=True,
        verbose_name="professores",
    )

    status = models.CharField(
        "situação",
        max_length=12,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Aluno"
        verbose_name_plural = "Alunos"
        ordering = ["name"]

    def save(self, *args, **kwargs):
        old_code = None

        if self.pk:
            old_code = (
                type(self).objects.filter(pk=self.pk)
                .values_list("code", flat=True)
                .first()
            )

        if not self.code:
            while True:
                candidate = f"ALU-{secrets.token_hex(4).upper()}"
                if not type(self).objects.filter(code=candidate).exists():
                    self.code = candidate
                    break

        super().save(*args, **kwargs)

        if old_code != self.code:
            StudentCodeHistory.objects.create(
                learner=self,
                previous_code=old_code or "",
                new_code=self.code,
            )

    def __str__(self):
        return f"{self.code} - {self.name}"


class LearnerGuardian(models.Model):
    learner = models.ForeignKey(
        Learner,
        on_delete=models.CASCADE,
        related_name="guardian_links",
    )
    guardian = models.ForeignKey(
        Guardian,
        on_delete=models.PROTECT,
        related_name="learner_links",
    )
    relationship = models.CharField("parentesco", max_length=50)
    is_primary = models.BooleanField("responsável principal", default=False)
    contact_authorized = models.BooleanField(
        "autorizado para contato",
        default=True,
    )
    notes = models.TextField("observações do vínculo", blank=True)

    class Meta:
        verbose_name = "Vínculo de responsável"
        verbose_name_plural = "Vínculos de responsáveis"
        constraints = [
            models.UniqueConstraint(
                fields=["learner", "guardian"],
                name="unique_learner_guardian",
            )
        ]

    def __str__(self):
        return f"{self.guardian} - {self.learner}"


class StudentCodeHistory(models.Model):
    learner = models.ForeignKey(
        Learner,
        on_delete=models.PROTECT,
        related_name="code_history",
    )
    previous_code = models.CharField("código anterior", max_length=20, blank=True)
    new_code = models.CharField("novo código", max_length=20)
    changed_at = models.DateTimeField(auto_now_add=True)

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="student_code_changes",
    )

    class Meta:
        verbose_name = "Histórico de código"
        verbose_name_plural = "Históricos de códigos"
        ordering = ["-changed_at"]

    def __str__(self):
        return f"{self.previous_code or 'Inicial'} → {self.new_code}"
