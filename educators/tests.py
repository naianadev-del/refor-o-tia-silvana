from decimal import Decimal

from django.contrib.auth.models import Permission
from django.test import TestCase
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from educators.models import TeacherProfile
from learning_tasks.models import LearningActivity
from learners.models import Guardian, Learner
from school_data.models import SupportNeed, Subject
from school_services.models import ScheduleEvent
from user_accounts.models import User


class TeacherActivityKanbanTests(TestCase):
    def setUp(self):
        self.teacher_user = User.objects.create_user(
            email="professora@example.com",
            password="test-password",
            role=User.Role.TEACHER,
        )
        self.teacher = TeacherProfile.objects.create(user=self.teacher_user)
        self.subject = Subject.objects.create(name="Matemática")
        self.activity = LearningActivity.objects.create(
            title="Atividade de teste",
            description="Descrição da atividade",
            teacher=self.teacher,
            subject=self.subject,
        )
        self.client.force_login(self.teacher_user)

    def test_teacher_board_shows_only_own_activities(self):
        response = self.client.get(reverse("educators:teacher_activity_kanban"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.activity.title)
        self.assertContains(response, "Pendente")
        self.assertContains(response, "Em andamento")
        self.assertContains(response, "Concluída")

    def test_authenticated_teacher_visiting_login_is_sent_to_kanban(self):
        response = self.client.get(reverse("educators:teacher_login"))

        self.assertRedirects(
            response,
            reverse("educators:teacher_dashboard"),
        )

    def test_teacher_logout_ends_session_and_returns_to_teacher_login(self):
        response = self.client.post(reverse("educators:teacher_logout"))

        self.assertRedirects(
            response,
            reverse("educators:teacher_login"),
            fetch_redirect_response=False,
        )
        dashboard = self.client.get(reverse("educators:teacher_dashboard"))
        self.assertRedirects(
            dashboard,
            f"{reverse('educators:teacher_login')}?next={reverse('educators:teacher_dashboard')}",
            fetch_redirect_response=False,
        )

    def test_teacher_dashboard_opens_with_new_pedagogical_sections(self):
        response = self.client.get(reverse("educators:teacher_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Painel do professor")
        self.assertContains(response, "Aulas de hoje")
        self.assertContains(response, reverse("educators:teacher_students"))

    def test_teacher_can_create_lesson_with_existing_models(self):
        start = timezone.now().replace(minute=0, second=0, microsecond=0)
        response = self.client.post(
            reverse("educators:teacher_lesson_create"),
            {
                "title": "Frações",
                "subject": self.subject.pk,
                "starts_at": start.strftime("%Y-%m-%dT%H:%M"),
                "ends_at": (start + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"),
                "location": "Sala 2",
                "content": "Introdução às frações",
                "description": "",
            },
        )

        self.assertRedirects(response, reverse("educators:teacher_lessons"))
        lesson = ScheduleEvent.objects.get(title="Frações")
        self.assertEqual(lesson.teacher, self.teacher)

    def test_teacher_activity_creation_appears_in_kanban(self):
        response = self.client.post(
            reverse("educators:teacher_activity_create"),
            {
                "title": "Nova atividade integrada",
                "subject": self.subject.pk,
                "description": "Descrição completa",
                "instructions": "",
                "workflow_status": LearningActivity.WorkflowStatus.PENDING,
            },
        )

        self.assertRedirects(response, reverse("educators:teacher_activity_kanban"))
        activity = LearningActivity.objects.get(title="Nova atividade integrada")
        self.assertEqual(activity.teacher, self.teacher)
        kanban = self.client.get(reverse("educators:teacher_activity_kanban"))
        self.assertContains(kanban, activity.title)

    def test_teacher_can_record_guardian_address_and_student_support_needs(self):
        support_need = SupportNeed.objects.get(code="LEARNING")
        response = self.client.post(
            reverse("educators:teacher_student_create"),
            {
                "name": "Joana Lima",
                "birth_date": "",
                "level": "ELEMENTARY_I",
                "school": "",
                "grade": "4º ano",
                "classroom": "Turma A",
                "support_needs": [support_need.pk],
                "support_needs_notes": "Precisa de apoio na leitura.",
                "status": "ACTIVE",
                "guardian_name": "Maria Lima",
                "guardian_phone": "85999999999",
                "guardian_email": "maria@example.com",
                "guardian_address": "Rua das Flores, 123, Centro, Fortaleza - CE, 60000-000",
                "relationship": "Mãe",
            },
        )

        learner = Learner.objects.get(name="Joana Lima")
        guardian = Guardian.objects.get(email="maria@example.com")
        self.assertRedirects(
            response,
            reverse("educators:teacher_student_detail", args=(learner.pk,)),
        )
        self.assertEqual(guardian.phone, "85999999999")
        self.assertEqual(
            guardian.address,
            "Rua das Flores, 123, Centro, Fortaleza - CE, 60000-000",
        )
        self.assertEqual(list(learner.support_needs.all()), [support_need])
        self.assertEqual(learner.support_needs_notes, "Precisa de apoio na leitura.")
        detail = self.client.get(
            reverse("educators:teacher_student_detail", args=(learner.pk,))
        )
        self.assertContains(detail, support_need.name)
        self.assertContains(detail, "Precisa de apoio na leitura.")

    def test_teacher_can_filter_assigned_students_by_support_need(self):
        support_need = SupportNeed.objects.get(code="TEA")
        learner = Learner.objects.create(
            name="Aluno vinculado",
            level=Learner.Level.ELEMENTARY_I,
        )
        learner.teachers.add(self.teacher)
        learner.support_needs.add(support_need)

        other_user = User.objects.create_user(
            email="other-teacher@example.com",
            password="test-password",
            role=User.Role.TEACHER,
        )
        other_teacher = TeacherProfile.objects.create(user=other_user)
        other_learner = Learner.objects.create(
            name="Aluno de outro professor",
            level=Learner.Level.ELEMENTARY_I,
        )
        other_learner.teachers.add(other_teacher)
        other_learner.support_needs.add(support_need)

        response = self.client.get(
            reverse("educators:teacher_students"),
            {"support_need": support_need.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["learners"]), [learner])
        self.assertContains(response, support_need.name)

    def test_admin_with_active_teacher_profile_can_sign_in_and_open_teacher_area(self):
        self.client.logout()
        admin_user = User.objects.create_superuser(
            email="admin-professor@example.com",
            password="admin-password",
        )
        TeacherProfile.objects.create(user=admin_user)

        response = self.client.post(
            reverse("educators:teacher_login"),
            {
                "username": "admin-professor@example.com",
                "password": "admin-password",
            },
        )

        self.assertRedirects(
            response,
            reverse("educators:teacher_dashboard"),
            fetch_redirect_response=False,
        )
        board = self.client.get(reverse("educators:teacher_activity_kanban"))
        self.assertEqual(board.status_code, 200)
        self.assertContains(board, reverse("educators:guardian_activity_inbox"))

    def test_admin_with_active_teacher_profile_remains_in_teacher_roll_call(self):
        self.client.logout()
        admin_user = User.objects.create_superuser(
            email="admin-chamada@example.com",
            password="admin-password",
        )
        TeacherProfile.objects.create(user=admin_user)

        self.client.force_login(admin_user)
        response = self.client.get(reverse("educators:virtual_roll_call"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Chamada dos professores")
        self.assertNotContains(response, "Kanban de atividades")

        director_response = self.client.get(
            reverse("educators:virtual_roll_call"),
            {"mode": "director"},
        )
        self.assertEqual(director_response.status_code, 200)
        self.assertContains(director_response, "Chamada dos professores")

    def test_admin_without_teacher_profile_can_sign_in_and_see_all_activities(self):
        self.client.logout()
        admin_user = User.objects.create_superuser(
            email="admin-sem-perfil@example.com",
            password="admin-password",
        )

        response = self.client.post(
            reverse("educators:teacher_login"),
            {
                "username": "admin-sem-perfil@example.com",
                "password": "admin-password",
            },
        )

        self.assertRedirects(
            response,
            reverse("educators:teacher_dashboard"),
            fetch_redirect_response=False,
        )
        dashboard = self.client.get(reverse("educators:teacher_dashboard"))
        board = self.client.get(reverse("educators:teacher_activity_kanban"))

        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(board.status_code, 200)
        self.assertContains(board, self.activity.title)
        self.assertTrue(TeacherProfile.objects.filter(user=admin_user).exists())

    def test_teacher_can_move_activity_to_another_column(self):
        response = self.client.post(
            reverse(
                "educators:update_activity_workflow_status",
                args=[self.activity.pk],
            ),
            {"status": LearningActivity.WorkflowStatus.IN_PROGRESS},
        )

        self.assertRedirects(
            response,
            reverse("educators:teacher_activity_kanban"),
        )
        self.activity.refresh_from_db()
        self.assertEqual(
            self.activity.workflow_status,
            LearningActivity.WorkflowStatus.IN_PROGRESS,
        )

    def test_teacher_cannot_change_another_teachers_activity(self):
        other_user = User.objects.create_user(
            email="outra@example.com",
            password="test-password",
            role=User.Role.TEACHER,
        )
        other_teacher = TeacherProfile.objects.create(user=other_user)
        other_activity = LearningActivity.objects.create(
            title="Atividade alheia",
            description="Descrição",
            teacher=other_teacher,
            subject=self.subject,
        )

        response = self.client.post(
            reverse(
                "educators:update_activity_workflow_status",
                args=[other_activity.pk],
            ),
            {"status": LearningActivity.WorkflowStatus.COMPLETED},
        )

        self.assertEqual(response.status_code, 404)
        other_activity.refresh_from_db()
        self.assertEqual(
            other_activity.workflow_status,
            LearningActivity.WorkflowStatus.PENDING,
        )


class TeacherProfileAdminSecurityTests(TestCase):
    def setUp(self):
        self.teacher_user = User.objects.create_user(
            email="teacher-profile@example.com",
            password="teacher-password",
            role=User.Role.TEACHER,
        )
        self.profile = TeacherProfile.objects.create(
            user=self.teacher_user,
            remuneration=Decimal("3200.00"),
            qualifications="Licenciatura em Pedagogia",
            has_child_enrolled=True,
        )

    def test_non_superuser_staff_cannot_view_or_change_remuneration(self):
        staff_user = User.objects.create_user(
            email="staff-profile@example.com",
            password="staff-password",
            is_staff=True,
        )
        staff_user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="educators",
                codename="change_teacherprofile",
            )
        )
        self.client.force_login(staff_user)
        url = reverse(
            "admin:educators_teacherprofile_change",
            args=(self.profile.pk,),
        )

        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'name="remuneration"')

        self.client.post(
            url,
            {
                "user": self.teacher_user.pk,
                "phone": "",
                "hire_date": "",
                "qualifications": "Licenciatura em Pedagogia",
                "has_child_enrolled": "on",
                "status": TeacherProfile.Status.ACTIVE,
                "remuneration": "99999.00",
                "_save": "Salvar",
            },
        )
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.remuneration, Decimal("3200.00"))

    def test_superuser_can_view_teacher_qualifications_and_remuneration(self):
        admin_user = User.objects.create_superuser(
            email="admin-profile@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)

        response = self.client.get(
            reverse(
                "admin:educators_teacherprofile_change",
                args=(self.profile.pk,),
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="remuneration"')
        self.assertContains(response, 'name="qualifications"')
