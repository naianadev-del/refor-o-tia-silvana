from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class TeacherProfile(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Ativo"
        INACTIVE = "INACTIVE", "Inativo"
        ON_LEAVE = "ON_LEAVE", "Afastado"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="teacher_profile",
        verbose_name="Conta do professor",
    )
    photo = models.ImageField(
        "foto do perfil",
        upload_to="teachers/profiles/%Y/%m/",
        blank=True,
        null=True,
    )
    phone = models.CharField(
        "telefone",
        max_length=20,
        blank=True,
    )
    hire_date = models.DateField(
        "data de entrada",
        null=True,
        blank=True,
    )
    qualifications = models.TextField(
        "qualificações profissionais",
        blank=True,
    )
    has_child_enrolled = models.BooleanField(
        "tem filho matriculado na Tia Silvana",
        blank=True,
        null=True,
    )
    remuneration = models.DecimalField(
        "remuneração",
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(0)],
    )
    status = models.CharField(
        "situação",
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    notes = models.TextField(
        "informações complementares",
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Perfil de professor"
        verbose_name_plural = "Perfis de professores"
        ordering = ["user__first_name", "user__last_name"]

    def __str__(self):
        return self.user.get_full_name() or self.user.email
