from django.urls import path

from educators import views

app_name = "educators"

urlpatterns = [
    path("login/", views.TeacherLoginView.as_view(), name="teacher_login"),
    path("sair/", views.TeacherLogoutView.as_view(), name="teacher_logout"),
    path("", views.teacher_dashboard, name="teacher_dashboard"),
    path("chamada/", views.virtual_roll_call, name="virtual_roll_call"),
    path("alunos/", views.teacher_students, name="teacher_students"),
    path("alunos/nova/", views.teacher_student_edit, name="teacher_student_create"),
    path("alunos/<int:learner_id>/", views.teacher_student_detail, name="teacher_student_detail"),
    path("alunos/<int:learner_id>/editar/", views.teacher_student_edit, name="teacher_student_edit"),
    path("alunos/<int:learner_id>/arquivar/", views.teacher_student_archive, name="teacher_student_archive"),
    path("aulas/", views.teacher_lessons, name="teacher_lessons"),
    path("aulas/nova/", views.teacher_lesson_edit, name="teacher_lesson_create"),
    path("aulas/<int:event_id>/editar/", views.teacher_lesson_edit, name="teacher_lesson_edit"),
    path("avaliacoes/", views.teacher_assessments, name="teacher_assessments"),
    path("avaliacoes/nova/", views.teacher_assessment_edit, name="teacher_assessment_create"),
    path("avaliacoes/<int:assessment_id>/", views.teacher_assessment_detail, name="teacher_assessment_detail"),
    path("diario/", views.teacher_diary, name="teacher_diary"),
    path("diario/nova/", views.teacher_diary_edit, name="teacher_diary_create"),
    path("diario/<int:progress_id>/editar/", views.teacher_diary_edit, name="teacher_diary_edit"),
    path("atividades/nova/", views.teacher_activity_edit, name="teacher_activity_create"),
    path("atividades/<int:activity_id>/editar/", views.teacher_activity_edit, name="teacher_activity_edit"),
    path("kanban/", views.teacher_activity_kanban, name="teacher_activity_kanban"),
    path(
        "kanban/<int:activity_id>/situacao/",
        views.update_activity_workflow_status,
        name="update_activity_workflow_status",
    ),
    path(
        "atividades-das-familias/",
        views.guardian_activity_inbox,
        name="guardian_activity_inbox",
    ),
]
