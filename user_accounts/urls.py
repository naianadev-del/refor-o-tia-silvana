from django.contrib.auth.views import LogoutView
from django.urls import path, reverse_lazy

from user_accounts import views

app_name = "user_accounts"

urlpatterns = [
    path("login/", views.GuardianLoginView.as_view(), name="guardian_login"),
    path(
        "sair/",
        LogoutView.as_view(next_page=reverse_lazy("user_accounts:guardian_login")),
        name="guardian_logout",
    ),
    path("", views.guardian_dashboard, name="guardian_dashboard"),
    path("turma/", views.guardian_classrooms, name="guardian_classrooms"),
    path(
        "atividades/nova/",
        views.submit_guardian_activity,
        name="submit_guardian_activity",
    ),
]
