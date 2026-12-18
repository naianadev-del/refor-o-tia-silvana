from django.urls import path
from django.contrib.auth.views import LogoutView
from django.urls import reverse_lazy

from academics import views

app_name = "academics"

urlpatterns = [
    path("login/", views.OwnerLoginView.as_view(), name="admin_login"),
    path(
        "sair/",
        LogoutView.as_view(next_page=reverse_lazy("academics:admin_login")),
        name="admin_logout",
    ),
    path("", views.admin_dashboard, name="admin_dashboard"),
    path("frequencia/", views.attendance_overview, name="attendance_overview"),
    path("atividades/<int:activity_id>/imprimir/", views.print_activity, name="print_activity"),
    path("cadastros/<str:app_label>/<str:model_name>/", views.management_model, name="management_model_list"),
    path("cadastros/<str:app_label>/<str:model_name>/<int:object_id>/", views.management_model, name="management_model_edit"),
]
