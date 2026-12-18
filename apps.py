from django.apps import AppConfig


class AcademicsConfig(AppConfig):
    name = 'academics'
    verbose_name = "Frequência e gestão escolar"

    def ready(self):
        from django.db.models import fields

        fields.BLANK_CHOICE_LABEL = "Selecione uma opção"
