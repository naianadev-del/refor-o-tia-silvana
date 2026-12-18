from django.db import models


class AttendanceRecord(models.Model):
    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Presente"
        ABSENT = "ABSENT", "Ausente"
        LATE = "LATE", "Atrasado"
        EXCUSED = "EXCUSED", "Falta justificada"

    classroom = models.ForeignKey(
        "school_data.Classroom",
        on_delete=models.PROTECT,
        related_name="attendance_records",
        verbose_name="turma",
    )
    learner = models.ForeignKey(
        "learners.Learner",
        on_delete=models.PROTECT,
        related_name="attendance_records",
        verbose_name="aluno",
    )
    attendance_date = models.DateField("data da chamada")
    status = models.CharField(
        "situação",
        max_length=10,
        choices=Status.choices,
        default=Status.PRESENT,
    )
    recorded_by = models.ForeignKey(
        "educators.TeacherProfile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_records",
        verbose_name="registrada por",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Registro de frequência"
        verbose_name_plural = "Registros de frequência"
        ordering = ["-attendance_date", "classroom__name", "learner__name"]
        constraints = [
            models.UniqueConstraint(
                fields=("classroom", "learner", "attendance_date"),
                name="unique_classroom_learner_attendance_date",
            )
        ]

    def __str__(self):
        return f"{self.learner} · {self.attendance_date} · {self.get_status_display()}"
