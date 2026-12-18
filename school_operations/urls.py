from django.urls import path
from . import views
app_name = "school_operations"
urlpatterns = [
    path("responsaveis/solicitacoes/", views.family_requests, name="family_requests"),
    path("pre-matricula/", views.pre_enrollment, name="pre_enrollment"),
]
