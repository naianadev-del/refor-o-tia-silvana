# Gerada pelo Django 6.1.4 em 2026-12-16 18:26

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('learning_tasks', '0002_guardianactivitysubmission'),
    ]

    operations = [
        migrations.AddField(
            model_name='learningactivity',
            name='workflow_status',
            field=models.CharField(choices=[('PENDING', 'Pendente'), ('IN_PROGRESS', 'Em andamento'), ('COMPLETED', 'Concluída')], default='PENDING', max_length=12, verbose_name='situação da atividade'),
        ),
    ]
