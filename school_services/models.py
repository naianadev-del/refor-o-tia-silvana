from django.conf import settings
from django.db import models

class StudentProgress(models.Model):
    learner = models.ForeignKey("learners.Learner", on_delete=models.CASCADE, related_name="progress_entries", verbose_name="aluno")
    teacher = models.ForeignKey("educators.TeacherProfile", on_delete=models.PROTECT, related_name="progress_entries", verbose_name="professor")
    recorded_on = models.DateField("data do registro")
    reading = models.TextField("desenvolvimento na leitura", blank=True)
    writing = models.TextField("desenvolvimento na escrita", blank=True)
    mathematics = models.TextField("raciocínio matemático", blank=True)
    reading_score = models.PositiveSmallIntegerField("nível de leitura (1 a 5; 0 = não avaliado)", default=0)
    writing_score = models.PositiveSmallIntegerField("nível de escrita (1 a 5; 0 = não avaliado)", default=0)
    mathematics_score = models.PositiveSmallIntegerField("nível de matemática (1 a 5; 0 = não avaliado)", default=0)
    difficulties = models.TextField("dificuldades identificadas", blank=True)
    achievements = models.TextField("conquistas", blank=True)
    observations = models.TextField("observações", blank=True)
    visible_to_guardian = models.BooleanField("visível ao responsável", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name = "Evolução individual do aluno"
        verbose_name_plural = "Fichas de evolução individual"
        ordering = ["-recorded_on", "learner__name"]
    def __str__(self): return f"{self.learner} · {self.recorded_on}"

class FinancialEntry(models.Model):
    class Kind(models.TextChoices):
        CHARGE = "CHARGE", "Mensalidade / cobrança"
        PAYMENT = "PAYMENT", "Pagamento recebido"
    class Status(models.TextChoices):
        OPEN = "OPEN", "Em aberto"
        PAID = "PAID", "Pago"
        OVERDUE = "OVERDUE", "Atrasado"
        CANCELLED = "CANCELLED", "Cancelado"
    learner = models.ForeignKey("learners.Learner", on_delete=models.PROTECT, related_name="financial_entries", verbose_name="aluno")
    kind = models.CharField("tipo", max_length=8, choices=Kind.choices, default=Kind.CHARGE)
    description = models.CharField("descrição", max_length=160)
    amount = models.DecimalField("valor (R$)", max_digits=10, decimal_places=2)
    due_date = models.DateField("vencimento")
    paid_on = models.DateField("data do pagamento", blank=True, null=True)
    status = models.CharField("situação", max_length=10, choices=Status.choices, default=Status.OPEN)
    notes = models.TextField("observações", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name = "Lançamento financeiro"
        verbose_name_plural = "Financeiro - mensalidades e pagamentos"
        ordering = ["-due_date", "learner__name"]
    def __str__(self): return f"{self.learner} · {self.description} · R$ {self.amount}"

class ScheduleEvent(models.Model):
    title = models.CharField("compromisso", max_length=150)
    description = models.TextField("descrição", blank=True)
    content = models.TextField("conteúdo da aula", blank=True)
    starts_at = models.DateTimeField("início")
    ends_at = models.DateTimeField("término", blank=True, null=True)
    classroom = models.ForeignKey("school_data.Classroom", on_delete=models.SET_NULL, blank=True, null=True, related_name="schedule_events", verbose_name="turma")
    learner = models.ForeignKey("learners.Learner", on_delete=models.SET_NULL, blank=True, null=True, related_name="schedule_events", verbose_name="aluno (opcional)")
    teacher = models.ForeignKey("educators.TeacherProfile", on_delete=models.PROTECT, related_name="schedule_events", verbose_name="professor", blank=True, null=True)
    subject = models.ForeignKey("school_data.Subject", on_delete=models.SET_NULL, related_name="schedule_events", verbose_name="disciplina", blank=True, null=True)
    learners = models.ManyToManyField("learners.Learner", related_name="scheduled_lessons", verbose_name="alunos", blank=True)
    location = models.CharField("local", max_length=120, blank=True)
    class Meta:
        verbose_name = "Evento da agenda"
        verbose_name_plural = "Agenda - horários e compromissos"
        ordering = ["starts_at"]
    def __str__(self): return f"{self.title} · {self.starts_at:%d/%m/%Y %H:%M}"

class SchoolNotice(models.Model):
    title = models.CharField("título", max_length=150)
    message = models.TextField("comunicado")
    published_at = models.DateTimeField("publicado em", auto_now_add=True)
    visible_to_guardians = models.BooleanField("visível aos responsáveis", default=True)
    active = models.BooleanField("ativo", default=True)
    class Meta:
        verbose_name = "Comunicado"
        verbose_name_plural = "Notificações e comunicados"
        ordering = ["-published_at"]
    def __str__(self): return self.title

class StudentDocument(models.Model):
    learner = models.ForeignKey("learners.Learner", on_delete=models.CASCADE, related_name="school_documents", verbose_name="aluno")
    title = models.CharField("nome do documento", max_length=150)
    file = models.FileField("arquivo", upload_to="school_documents/%Y/%m/")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    visible_to_guardian = models.BooleanField("visível ao responsável", default=False)
    class Meta:
        verbose_name = "Documento do aluno"
        verbose_name_plural = "Documentos dos alunos"
        ordering = ["-uploaded_at"]
    def __str__(self): return f"{self.title} · {self.learner}"

class ParticipationCertificate(models.Model):
    learner = models.ForeignKey("learners.Learner", on_delete=models.PROTECT, related_name="certificates", verbose_name="aluno")
    title = models.CharField("título do certificado", max_length=150)
    description = models.TextField("descrição", blank=True)
    issued_on = models.DateField("data de emissão")
    file = models.FileField("arquivo do certificado", upload_to="certificates/", blank=True, null=True)
    class Meta:
        verbose_name = "Certificado de participação"
        verbose_name_plural = "Certificados"
        ordering = ["-issued_on"]
    def __str__(self): return f"{self.title} · {self.learner}"
