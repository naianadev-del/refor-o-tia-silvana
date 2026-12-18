from django.contrib import admin
from django.urls import include, path

from config import views

admin.site.site_header = "Reforço Escolar da Tia Silvana"
admin.site.site_title = "Administração | Tia Silvana"
admin.site.index_title = "Painel de administração"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("offline/", views.offline_page, name="offline_page"),
    path("manifest.webmanifest", views.web_manifest, name="web_manifest"),
    path("service-worker.js", views.service_worker, name="service_worker"),
    path("media/<path:file_path>", views.protected_media, name="protected_media"),
    path("baixar-projeto/", views.download_project, name="download_project"),
    path("", views.area_selection, name="area_selection"),
    path("", include("school_operations.urls")),
    path(
        "responsaveis/",
        include("user_accounts.urls"),
    ),
    path(
        "gestao/",
        include("academics.urls"),
    ),
    path(
        "professor/",
        include("educators.urls"),
    ),
    path(
        "relatorios/",
        include("pedagogical_reports.urls"),
    ),
]
