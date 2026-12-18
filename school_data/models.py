from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q
from django.utils import timezone


class SchoolGrade(models.TextChoices):
    EARLY_CHILDHOOD = "Educação infantil", "Educação infantil"
    YEAR_1 = "1º ano", "1º ano"
    YEAR_2 = "2º ano", "2º ano"
    YEAR_3 = "3º ano", "3º ano"
    YEAR_4 = "4º ano", "4º ano"
    YEAR_5 = "5º ano", "5º ano"
    YEAR_6 = "6º ano", "6º ano"
    YEAR_7 = "7º ano", "7º ano"
    YEAR_8 = "8º ano", "8º ano"


class School(models.Model):
    name = models.CharField("nome da escola", max_length=150, unique=True)
    is_active = models.BooleanField("ativa", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Escola"
        verbose_name_plural = "Escolas"
        ordering = ["name"]

    def __str__(self):
        return self.name


class SupportNeed(models.Model):
    code = models.CharField("código", max_length=32, unique=True)
    name = models.CharField("deficiência/necessidade de apoio", max_length=120, unique=True)
    sort_order = models.PositiveSmallIntegerField("ordem", default=0)
    is_active = models.BooleanField("ativa", default=True)

    class Meta:
        verbose_name = "Deficiência/necessidade de apoio"
        verbose_name_plural = "Deficiências/necessidades de apoio"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class Collaborator(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Ativo"
        INACTIVE = "INACTIVE", "Inativo"

    name = models.CharField("nome completo", max_length=150)
    job_title = models.CharField("cargo/função", max_length=100)
    phone = models.CharField("telefone", max_length=20, blank=True)
    email = models.EmailField("e-mail", blank=True)
    hire_date = models.DateField("data de entrada", blank=True, null=True)
    status = models.CharField(
        "situação",
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    notes = models.TextField("observações", blank=True)

    class Meta:
        verbose_name = "Colaborador"
        verbose_name_plural = "Colaboradores"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} - {self.job_title}"


class Subject(models.Model):
    name = models.CharField("nome da disciplina", max_length=100, unique=True)
    description = models.TextField("descrição", blank=True)
    is_active = models.BooleanField("ativa", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Disciplina"
        verbose_name_plural = "Disciplinas"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Classroom(models.Model):
    class Shift(models.TextChoices):
        MORNING = "MORNING", "Manhã"
        AFTERNOON = "AFTERNOON", "Tarde"
        EVENING = "EVENING", "Noite"
        FLEXIBLE = "FLEXIBLE", "Flexível"

    name = models.CharField("nome da turma", max_length=100)
    school = models.ForeignKey(
        School,
        on_delete=models.PROTECT,
        related_name="classrooms",
        verbose_name="escola",
        blank=False,
        null=True,
    )
    grade = models.CharField(
        "ano escolar",
        max_length=50,
        choices=SchoolGrade.choices,
    )
    school_year = models.PositiveIntegerField("ano letivo")
    shift = models.CharField(
        "turno",
        max_length=12,
        choices=Shift.choices,
        default=Shift.FLEXIBLE,
    )
    capacity = models.PositiveIntegerField("capacidade", default=0)
    subjects = models.ManyToManyField(
        Subject,
        through="ClassroomSubject",
        related_name="classrooms",
        verbose_name="disciplinas",
        blank=True,
    )
    is_active = models.BooleanField("ativa", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Turma"
        verbose_name_plural = "Turmas"
        ordering = ["-school_year", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "name", "school_year"],
                name="unique_classroom_school_year",
            )
        ]

    def __str__(self):
        return f"{self.name} - {self.school_year}"


class Enrollment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Ativa"
        COMPLETED = "COMPLETED", "Concluída"
        TRANSFERRED = "TRANSFERRED", "Transferida"
        CANCELLED = "CANCELLED", "Cancelada"

    learner = models.ForeignKey(
        "learners.Learner",
        on_delete=models.PROTECT,
        related_name="enrollments",
        verbose_name="aluno",
    )
    classroom = models.ForeignKey(
        Classroom,
        on_delete=models.PROTECT,
        related_name="enrollments",
        verbose_name="turma",
    )
    enrollment_date = models.DateField("data da matrícula", auto_now_add=True)
    status = models.CharField(
        "situação",
        max_length=12,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    notes = models.TextField("observações", blank=True)

    class Meta:
        verbose_name = "Matrícula"
        verbose_name_plural = "Matrículas"
        ordering = ["-enrollment_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["learner", "classroom"],
                name="unique_learner_classroom",
            ),
            models.UniqueConstraint(
                fields=["learner"],
                condition=Q(status="ACTIVE"),
                name="unique_active_enrollment_per_learner",
            ),
        ]

    def __str__(self):
        return f"{self.learner} - {self.classroom}"

    def clean(self):
        super().clean()
        if (
            self.status == self.Status.ACTIVE
            and self.learner_id
            and type(self).objects.filter(
                learner_id=self.learner_id,
                status=self.Status.ACTIVE,
            ).exclude(pk=self.pk).exists()
        ):
            raise ValidationError({
                "learner": "O aluno já possui uma matrícula ativa em outra turma."
            })

    @staticmethod
    def _sync_learner_classroom(learner_id, using):
        active_enrollment = (
            Enrollment.objects.using(using)
            .filter(learner_id=learner_id, status=Enrollment.Status.ACTIVE)
            .select_related("classroom")
            .first()
        )
        learner_values = (
            {
                "classroom": active_enrollment.classroom.name,
                "grade": active_enrollment.classroom.grade,
            }
            if active_enrollment
            else {"classroom": "", "grade": ""}
        )
        learner_values["updated_at"] = timezone.now()
        from learners.models import Learner

        Learner.objects.using(using).filter(pk=learner_id).update(**learner_values)

    def save(self, *args, **kwargs):
        using = kwargs.get("using") or self._state.db
        previous_status = None
        if self.pk:
            previous_status = (
                type(self).objects.using(using)
                .filter(pk=self.pk)
                .values_list("status", flat=True)
                .first()
            )

        with transaction.atomic(using=using):
            super().save(*args, **kwargs)
            if self.status == self.Status.ACTIVE or previous_status == self.Status.ACTIVE:
                self._sync_learner_classroom(self.learner_id, using)

    def delete(self, *args, **kwargs):
        using = kwargs.get("using") or self._state.db
        learner_id = self.learner_id
        was_active = self.status == self.Status.ACTIVE
        with transaction.atomic(using=using):
            result = super().delete(*args, **kwargs)
            if was_active:
                self._sync_learner_classroom(learner_id, using)
        return result


class ClassroomSubject(models.Model):
    classroom = models.ForeignKey(
        Classroom,
        on_delete=models.CASCADE,
        related_name="subject_assignments",
        verbose_name="turma",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.PROTECT,
        related_name="class_assignments",
        verbose_name="disciplina",
    )
    teachers = models.ManyToManyField(
        "educators.TeacherProfile",
        related_name="classroom_subjects",
        verbose_name="professores responsáveis",
        blank=True,
    )

    class Meta:
        verbose_name = "Disciplina da turma"
        verbose_name_plural = "Disciplinas das turmas"
        constraints = [
            models.UniqueConstraint(
                fields=["classroom", "subject"],
                name="unique_classroom_subject",
            )
        ]

    def __str__(self):
        return f"{self.subject} - {self.classroom}"
