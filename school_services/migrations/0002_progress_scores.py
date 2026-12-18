from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("school_services", "0001_initial")]
    operations = [
        migrations.AddField(model_name="studentprogress", name="reading_score", field=models.PositiveSmallIntegerField(default=0, verbose_name="nível de leitura (1 a 5; 0 = não avaliado)")),
        migrations.AddField(model_name="studentprogress", name="writing_score", field=models.PositiveSmallIntegerField(default=0, verbose_name="nível de escrita (1 a 5; 0 = não avaliado)")),
        migrations.AddField(model_name="studentprogress", name="mathematics_score", field=models.PositiveSmallIntegerField(default=0, verbose_name="nível de matemática (1 a 5; 0 = não avaliado)")),
    ]
