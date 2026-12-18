from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone

class Migration(migrations.Migration):
    initial = True
    dependencies = [
        ('learners', '0002_guardian_user'),
        ('school_services', '0002_progress_scores'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(name='AuthorizedPickup', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('full_name', models.CharField(max_length=150, verbose_name='nome da pessoa autorizada')),
            ('relationship', models.CharField(max_length=60, verbose_name='parentesco')),
            ('phone', models.CharField(blank=True, max_length=20, verbose_name='telefone')),
            ('document_number', models.CharField(blank=True, max_length=40, verbose_name='documento de identificação')),
            ('notes', models.TextField(blank=True, verbose_name='observações')),
            ('active', models.BooleanField(default=True, verbose_name='autorização ativa')),
            ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='cadastrada em')),
            ('guardian', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='pickup_authorizations', to='learners.guardian', verbose_name='responsável que autorizou')),
            ('learner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='authorized_pickups', to='learners.learner', verbose_name='aluno')),
        ], options={'verbose_name':'Autorização de saída','verbose_name_plural':'Autorizações de saída','ordering':['learner__name','full_name']}),
        migrations.CreateModel(name='MeetingRequest', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('requested_date', models.DateField(verbose_name='data desejada')), ('requested_time', models.TimeField(blank=True, null=True, verbose_name='horário desejado')),
            ('reason', models.TextField(verbose_name='motivo da reunião')), ('status', models.CharField(choices=[('REQUESTED','Solicitada'),('CONFIRMED','Confirmada'),('COMPLETED','Concluída'),('CANCELLED','Cancelada')], default='REQUESTED', max_length=12, verbose_name='situação')),
            ('teacher_response', models.TextField(blank=True, verbose_name='resposta da professora')), ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='solicitada em')),
            ('guardian', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='meeting_requests', to='learners.guardian', verbose_name='responsável')),
            ('learner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='meeting_requests', to='learners.learner', verbose_name='aluno')),
        ], options={'verbose_name':'Solicitação de reunião','verbose_name_plural':'Solicitações de reunião','ordering':['-created_at']}),
        migrations.CreateModel(name='ActivityAuthorization', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('activity_name', models.CharField(max_length=160, verbose_name='atividade')), ('description', models.TextField(blank=True, verbose_name='descrição')),
            ('event_date', models.DateField(blank=True, null=True, verbose_name='data da atividade')),
            ('status', models.CharField(choices=[('PENDING','Aguardando autorização'),('AUTHORIZED','Autorizada'),('DENIED','Não autorizada')], default='PENDING', max_length=12, verbose_name='situação')),
            ('guardian_name', models.CharField(blank=True, max_length=150, verbose_name='nome de quem autorizou')), ('authorized_at', models.DateTimeField(blank=True, null=True, verbose_name='data da autorização')),
            ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='criada em')),
            ('guardian', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='activity_authorizations', to='learners.guardian', verbose_name='responsável')),
            ('learner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='activity_authorizations', to='learners.learner', verbose_name='aluno')),
        ], options={'verbose_name':'Autorização de atividade','verbose_name_plural':'Autorizações de atividades','ordering':['-created_at']}),
        migrations.CreateModel(name='MonthlySummary', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('year', models.PositiveSmallIntegerField(verbose_name='ano')), ('month', models.PositiveSmallIntegerField(verbose_name='mês')),
            ('attendance_percent', models.DecimalField(decimal_places=2, default=0, max_digits=5, verbose_name='frequência (%)')),
            ('activities_completed', models.PositiveIntegerField(default=0, verbose_name='atividades realizadas')),
            ('subjects_studied', models.TextField(blank=True, verbose_name='conteúdos estudados')), ('progress_notes', models.TextField(blank=True, verbose_name='evolução pedagógica')),
            ('teacher_comments', models.TextField(blank=True, verbose_name='comentários da professora')), ('published', models.BooleanField(default=False, verbose_name='visível ao responsável')),
            ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='criado em')),
            ('guardian', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='monthly_summaries', to='learners.guardian', verbose_name='responsável')),
            ('learner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='monthly_summaries', to='learners.learner', verbose_name='aluno')),
        ], options={'verbose_name':'Resumo mensal do aluno','verbose_name_plural':'Resumos mensais','ordering':['-year','-month','learner__name']}),
        migrations.AddConstraint(model_name='monthlysummary', constraint=models.UniqueConstraint(fields=('learner','year','month'), name='unique_monthly_summary_learner')),
        migrations.CreateModel(name='PreEnrollmentRequest', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('student_name', models.CharField(max_length=150, verbose_name='nome do aluno')), ('birth_date', models.DateField(blank=True, null=True, verbose_name='data de nascimento')),
            ('grade', models.CharField(blank=True, max_length=60, verbose_name='série/ano escolar')), ('guardian_name', models.CharField(max_length=150, verbose_name='nome do responsável')),
            ('phone', models.CharField(max_length=20, verbose_name='telefone')), ('email', models.EmailField(blank=True, max_length=254, verbose_name='e-mail')),
            ('desired_shift', models.CharField(blank=True, max_length=30, verbose_name='turno desejado')), ('notes', models.TextField(blank=True, verbose_name='observações')), ('privacy_consent', models.BooleanField(default=False, verbose_name='responsável declara ciência do uso dos dados')),
            ('status', models.CharField(choices=[('RECEIVED','Recebida'),('UNDER_REVIEW','Em análise'),('APPROVED','Aprovada'),('REJECTED','Não aprovada')], default='RECEIVED', max_length=14, verbose_name='situação')),
            ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='recebida em')),
        ], options={'verbose_name':'Pré-matrícula online','verbose_name_plural':'Pré-matrículas online','ordering':['-created_at']}),
        migrations.CreateModel(name='WaitingListEntry', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('student_name', models.CharField(max_length=150, verbose_name='nome do aluno')), ('grade', models.CharField(blank=True, max_length=60, verbose_name='série/ano')),
            ('desired_shift', models.CharField(blank=True, max_length=30, verbose_name='turno desejado')), ('guardian_name', models.CharField(max_length=150, verbose_name='responsável')),
            ('phone', models.CharField(max_length=20, verbose_name='telefone')), ('registered_on', models.DateField(default=django.utils.timezone.localdate, verbose_name='data de inscrição')),
            ('status', models.CharField(choices=[('WAITING','Aguardando'),('CONTACTED','Responsável contatado'),('OFFERED','Vaga oferecida'),('ENROLLED','Matriculado'),('CLOSED','Encerrado')], default='WAITING', max_length=12, verbose_name='situação')),
            ('notes', models.TextField(blank=True, verbose_name='observações')),
        ], options={'verbose_name':'Lista de espera','verbose_name_plural':'Lista de espera','ordering':['registered_on','id']}),
        migrations.CreateModel(name='SchoolMaterial', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('name', models.CharField(max_length=140, unique=True, verbose_name='material')), ('category', models.CharField(blank=True, max_length=80, verbose_name='categoria')),
            ('quantity', models.PositiveIntegerField(default=0, verbose_name='quantidade disponível')), ('unit', models.CharField(default='unidade', max_length=30, verbose_name='unidade')),
            ('minimum_stock', models.PositiveIntegerField(default=0, verbose_name='estoque mínimo')), ('location', models.CharField(blank=True, max_length=100, verbose_name='local de armazenamento')),
            ('notes', models.TextField(blank=True, verbose_name='observações')), ('updated_at', models.DateTimeField(auto_now=True, verbose_name='atualizado em')),
        ], options={'verbose_name':'Material escolar','verbose_name_plural':'Estoque de materiais','ordering':['name']}),
        migrations.CreateModel(name='MaterialMovement', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('kind', models.CharField(choices=[('ENTRY','Entrada'),('EXIT','Saída')], max_length=5, verbose_name='movimentação')), ('quantity', models.PositiveIntegerField(verbose_name='quantidade')),
            ('reason', models.CharField(blank=True, max_length=180, verbose_name='motivo')), ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='data')),
            ('material', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='movements', to='school_operations.schoolmaterial', verbose_name='material')),
            ('performed_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name='registrado por')),
        ], options={'verbose_name':'Movimentação de material','verbose_name_plural':'Movimentações de materiais','ordering':['-created_at']}),
        migrations.CreateModel(name='PaymentReceipt', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('receipt_number', models.CharField(max_length=40, unique=True, verbose_name='número do recibo')), ('issued_on', models.DateField(default=django.utils.timezone.localdate, verbose_name='emitido em')),
            ('payer_name', models.CharField(max_length=150, verbose_name='pagador')), ('description', models.CharField(max_length=180, verbose_name='descrição')),
            ('notes', models.TextField(blank=True, verbose_name='observações')), ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='criado em')),
            ('financial_entry', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name='receipt', to='school_services.financialentry', verbose_name='lançamento financeiro')),
        ], options={'verbose_name':'Recibo de pagamento','verbose_name_plural':'Recibos de pagamento','ordering':['-issued_on']}),
        migrations.CreateModel(name='AuditEvent', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('action', models.CharField(max_length=100, verbose_name='ação')), ('object_type', models.CharField(max_length=100, verbose_name='tipo de registro')),
            ('object_id', models.CharField(blank=True, max_length=80, verbose_name='identificador')), ('object_label', models.CharField(blank=True, max_length=200, verbose_name='registro')),
            ('details', models.JSONField(blank=True, default=dict, verbose_name='detalhes')), ('ip_address', models.GenericIPAddressField(blank=True, null=True, verbose_name='endereço IP')),
            ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='data e hora')),
            ('actor', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name='usuário')),
        ], options={'verbose_name':'Histórico de alteração','verbose_name_plural':'Histórico de alterações','ordering':['-created_at']}),
        migrations.CreateModel(name='DeletedRecord', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('original_app', models.CharField(max_length=100, verbose_name='aplicativo original')), ('original_model', models.CharField(max_length=100, verbose_name='modelo original')),
            ('original_id', models.CharField(max_length=80, verbose_name='ID original')), ('object_label', models.CharField(max_length=200, verbose_name='registro excluído')),
            ('snapshot', models.JSONField(default=dict, verbose_name='cópia dos dados')), ('deleted_at', models.DateTimeField(auto_now_add=True, verbose_name='excluído em')),
            ('restored', models.BooleanField(default=False, verbose_name='restaurado')), ('notes', models.TextField(blank=True, verbose_name='observações')),
            ('deleted_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL, verbose_name='excluído por')),
        ], options={'verbose_name':'Registro na lixeira','verbose_name_plural':'Lixeira inteligente','ordering':['-deleted_at']}),
    ]
