from io import BytesIO
from datetime import timedelta
from tempfile import TemporaryDirectory

from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from academics.models import AttendanceRecord
from educators.models import TeacherProfile
from learning_tasks.models import LearningActivity
from learners.models import Guardian, Learner, LearnerGuardian
from pedagogical_reports.models import PedagogicalReport
from school_services.models import FinancialEntry, StudentDocument
from school_data.models import Classroom, Enrollment, School, Subject, SupportNeed
from user_accounts.admin_forms import AdminUserCreationForm
from user_accounts.models import User


class GuardianPortalTests(TestCase):
    def setUp(self):
        self.guardian_user = User.objects.create_user(
            email="family@example.com",
            password="family-password",
            role=User.Role.GUARDIAN,
        )
        self.guardian = Guardian.objects.create(
            name="Responsável de Ana",
            phone="85999999999",
            user=self.guardian_user,
        )
        self.teacher_user = User.objects.create_user(
            email="teacher@example.com",
            password="teacher-password",
            role=User.Role.TEACHER,
            first_name="Professora",
            last_name="Maria",
        )
        self.teacher = TeacherProfile.objects.create(user=self.teacher_user)
        self.subject = Subject.objects.create(name="Matemática")
        self.school = School.objects.create(name="Colégio Central")
        self.support_need = SupportNeed.objects.get(code="TEA")
        self.child = Learner.objects.create(
            name="Ana Silva",
            level=Learner.Level.ELEMENTARY_I,
            grade="4º ano",
            school=self.school,
        )
        self.child.support_needs.add(self.support_need)
        self.child.support_needs_notes = "Informação de apoio confidencial"
        self.child.save(update_fields=["support_needs_notes", "updated_at"])
        self.other_child = Learner.objects.create(
            name="Bruno Souza",
            level=Learner.Level.ELEMENTARY_I,
            grade="4º ano",
        )
        LearnerGuardian.objects.create(
            guardian=self.guardian,
            learner=self.child,
            relationship="Mãe",
        )
        self.child.teachers.add(self.teacher)
        PedagogicalReport.objects.create(
            learner=self.child,
            teacher=self.teacher,
            subject=self.subject,
            period=PedagogicalReport.Period.MONTHLY,
            start_date="2026-12-01",
            end_date="2026-12-31",
            observed_progress="Avanço no raciocínio matemático.",
            points_to_strengthen="Praticar multiplicação.",
            status=PedagogicalReport.Status.SENT,
        )
        PedagogicalReport.objects.create(
            learner=self.child,
            teacher=self.teacher,
            subject=self.subject,
            period=PedagogicalReport.Period.MONTHLY,
            start_date="2026-11-01",
            end_date="2026-11-30",
            observed_progress="Relatório do mês anterior.",
            points_to_strengthen="Continuar praticando.",
            status=PedagogicalReport.Status.SENT,
        )
        PedagogicalReport.objects.create(
            learner=self.other_child,
            teacher=self.teacher,
            subject=self.subject,
            period=PedagogicalReport.Period.MONTHLY,
            start_date="2026-12-01",
            end_date="2026-12-31",
            observed_progress="Informação privada de outro aluno.",
            points_to_strengthen="Praticar leitura.",
            status=PedagogicalReport.Status.SENT,
        )

    def test_guardian_sees_only_linked_children_reports_for_selected_month(self):
        self.client.force_login(self.guardian_user)
        response = self.client.get(
            reverse("user_accounts:guardian_dashboard"),
            {"year": 2026, "month": 12, "day": 15},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Avanço no raciocínio matemático.")
        self.assertNotContains(response, "Informação privada de outro aluno.")
        self.assertNotContains(response, "Relatório do mês anterior.")

    def test_guardian_login_and_logout(self):
        login = self.client.post(
            reverse("user_accounts:guardian_login"),
            {
                "username": self.guardian_user.email,
                "password": "family-password",
            },
        )
        self.assertRedirects(
            login,
            reverse("user_accounts:guardian_dashboard"),
            fetch_redirect_response=False,
        )

        logout = self.client.post(reverse("user_accounts:guardian_logout"))
        self.assertRedirects(
            logout,
            reverse("user_accounts:guardian_login"),
            fetch_redirect_response=False,
        )
        dashboard = self.client.get(reverse("user_accounts:guardian_dashboard"))
        self.assertRedirects(
            dashboard,
            f"{reverse('user_accounts:guardian_login')}?next={reverse('user_accounts:guardian_dashboard')}",
            fetch_redirect_response=False,
        )

    def test_superuser_can_sign_in_to_family_area_and_see_all_children(self):
        admin_user = User.objects.create_superuser(
            email="admin-families@example.com",
            password="admin-password",
        )

        response = self.client.post(
            reverse("user_accounts:guardian_login"),
            {
                "username": admin_user.email,
                "password": "admin-password",
            },
        )

        self.assertRedirects(
            response,
            reverse("user_accounts:guardian_dashboard"),
            fetch_redirect_response=False,
        )
        dashboard = self.client.get(reverse("user_accounts:guardian_dashboard"))

        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, "Ana Silva")
        self.assertContains(dashboard, "Bruno Souza")

    def test_family_classroom_tab_shows_only_the_linked_childs_classmates(self):
        classroom = Classroom.objects.create(
            name="Turma Azul",
            school=self.school,
            grade="4º ano",
            school_year=2026,
        )
        Enrollment.objects.create(learner=self.child, classroom=classroom)
        Enrollment.objects.create(learner=self.other_child, classroom=classroom)

        unrelated_child = Learner.objects.create(
            name="Carla Oliveira",
            level=Learner.Level.ELEMENTARY_I,
            grade="4º ano",
        )
        other_classroom = Classroom.objects.create(
            name="Turma Verde",
            grade="4º ano",
            school_year=2026,
        )
        Enrollment.objects.create(
            learner=unrelated_child,
            classroom=other_classroom,
        )

        self.client.force_login(self.guardian_user)
        response = self.client.get(reverse("user_accounts:guardian_classrooms"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Turma e colegas")
        self.assertContains(response, "Turma Azul")
        self.assertContains(response, "Colégio Central")
        self.assertContains(response, "Bruno Souza")
        self.assertNotContains(response, "Carla Oliveira")
        self.assertNotContains(response, self.support_need.name)
        self.assertNotContains(response, "Informação de apoio confidencial")
        self.assertContains(
            response,
            reverse("user_accounts:guardian_classrooms"),
        )

    def test_family_classroom_tab_explains_when_a_child_has_no_active_enrollment(self):
        self.client.force_login(self.guardian_user)

        response = self.client.get(reverse("user_accounts:guardian_classrooms"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Turma não informada")
        self.assertContains(response, "Ana Silva")

    def test_redesigned_reports_use_the_shared_theme_layout(self):
        admin_user = User.objects.create_superuser(
            email="admin@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)

        report = PedagogicalReport.objects.filter(learner=self.child).first()
        list_response = self.client.get(reverse("pedagogical_reports:report_list"))
        detail_response = self.client.get(
            reverse("pedagogical_reports:report_detail", args=(report.pk,))
        )

        self.assertContains(list_response, "css/portal.css")
        self.assertContains(list_response, "Relatórios pedagógicos")
        self.assertContains(detail_response, "css/portal.css")
        self.assertContains(detail_response, "Avanços observados")

    def test_calendar_shows_school_activity_only_on_its_due_date(self):
        activity = LearningActivity.objects.create(
            title="Exercícios de multiplicação",
            description="Resolver as questões 1 a 5.",
            teacher=self.teacher,
            subject=self.subject,
            due_date="2026-12-15",
        )
        activity.learners.add(self.child)
        self.client.force_login(self.guardian_user)

        selected_day = self.client.get(
            reverse("user_accounts:guardian_dashboard"),
            {"year": 2026, "month": 12, "day": 15},
        )
        other_day = self.client.get(
            reverse("user_accounts:guardian_dashboard"),
            {"year": 2026, "month": 12, "day": 16},
        )

        self.assertContains(selected_day, "Exercícios de multiplicação")
        self.assertNotContains(other_day, "Exercícios de multiplicação")

    def test_family_dashboard_summarizes_attendance_and_limits_alerts_to_linked_children(self):
        today = timezone.localdate()
        classroom = Classroom.objects.create(
            name="Turma de Ana",
            school=self.school,
            grade="4º ano",
            school_year=today.year,
        )
        AttendanceRecord.objects.create(
            classroom=classroom,
            learner=self.child,
            attendance_date=today - timedelta(days=1),
            status=AttendanceRecord.Status.PRESENT,
        )
        AttendanceRecord.objects.create(
            classroom=classroom,
            learner=self.child,
            attendance_date=today - timedelta(days=2),
            status=AttendanceRecord.Status.ABSENT,
        )
        AttendanceRecord.objects.create(
            classroom=classroom,
            learner=self.other_child,
            attendance_date=today - timedelta(days=1),
            status=AttendanceRecord.Status.ABSENT,
        )
        FinancialEntry.objects.create(
            learner=self.child,
            description="Mensalidade de dezembro",
            amount="250.00",
            due_date=today + timedelta(days=3),
        )
        FinancialEntry.objects.create(
            learner=self.other_child,
            description="Cobrança de outro aluno",
            amount="300.00",
            due_date=today + timedelta(days=2),
        )
        FinancialEntry.objects.create(
            learner=self.child,
            description="Cobrança quitada",
            amount="100.00",
            due_date=today + timedelta(days=2),
            status=FinancialEntry.Status.PAID,
        )
        FinancialEntry.objects.create(
            learner=self.child,
            description="Cobrança fora do período",
            amount="100.00",
            due_date=today + timedelta(days=8),
        )
        self.client.force_login(self.guardian_user)

        response = self.client.get(reverse("user_accounts:guardian_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "50% de presença")
        self.assertContains(response, "Faltas nos últimos 30 dias")
        self.assertContains(response, "Mensalidade de dezembro")
        self.assertNotContains(response, "Cobrança de outro aluno")
        self.assertNotContains(response, "Cobrança quitada")
        self.assertNotContains(response, "Cobrança fora do período")
        self.assertNotContains(response, self.other_child.name)

    def test_guardian_cannot_see_unshared_school_activity(self):
        activity = LearningActivity.objects.create(
            title="Atividade privada da escola",
            description="Não compartilhar com responsáveis.",
            teacher=self.teacher,
            subject=self.subject,
            due_date="2026-12-15",
            is_shared=False,
        )
        activity.learners.add(self.child)
        self.client.force_login(self.guardian_user)

        response = self.client.get(
            reverse("user_accounts:guardian_dashboard"),
            {"year": 2026, "month": 12, "day": 15},
        )

        self.assertNotContains(response, activity.title)

    def test_guardian_can_download_only_shared_documents_of_linked_children(self):
        self.client.force_login(self.guardian_user)
        with TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                own_document = StudentDocument.objects.create(
                    learner=self.child,
                    title="Documento compartilhado",
                    visible_to_guardian=True,
                )
                own_document.file.save(
                    "shared.txt",
                    SimpleUploadedFile("shared.txt", b"conteudo"),
                    save=True,
                )
                private_document = StudentDocument.objects.create(
                    learner=self.child,
                    title="Documento privado",
                    visible_to_guardian=False,
                )
                private_document.file.save(
                    "private.txt",
                    SimpleUploadedFile("private.txt", b"privado"),
                    save=True,
                )
                other_document = StudentDocument.objects.create(
                    learner=self.other_child,
                    title="Documento de outra família",
                    visible_to_guardian=True,
                )
                other_document.file.save(
                    "other.txt",
                    SimpleUploadedFile("other.txt", b"outra familia"),
                    save=True,
                )

                own_response = self.client.get(
                    reverse(
                        "protected_media",
                        kwargs={"file_path": own_document.file.name},
                    )
                )
                private_response = self.client.get(
                    reverse(
                        "protected_media",
                        kwargs={"file_path": private_document.file.name},
                    )
                )
                other_response = self.client.get(
                    reverse(
                        "protected_media",
                        kwargs={"file_path": other_document.file.name},
                    )
                )

                self.assertEqual(own_response.status_code, 200)
                self.assertEqual(own_response["Cache-Control"], "private, no-store")
                self.assertEqual(private_response.status_code, 404)
                self.assertEqual(other_response.status_code, 404)
                own_response.close()

    def test_guardian_submission_is_visible_to_assigned_teacher(self):
        self.client.force_login(self.guardian_user)
        response = self.client.post(
            reverse("user_accounts:submit_guardian_activity"),
            {
                "learner": self.child.pk,
                "title": "Leitura em casa",
                "description": "Ler o capítulo indicado.",
                "activity_date": "2026-12-15",
            },
        )
        self.assertEqual(response.status_code, 302)

        self.client.force_login(self.teacher_user)
        inbox = self.client.get(reverse("educators:guardian_activity_inbox"))

        self.assertEqual(inbox.status_code, 200)
        self.assertContains(inbox, "Leitura em casa")
        self.assertContains(inbox, "Ana Silva")

    def test_teacher_sign_in_opens_dashboard_and_family_inbox_remains_accessible(self):
        response = self.client.post(
            reverse("educators:teacher_login"),
            {
                "username": "teacher@example.com",
                "password": "teacher-password",
            },
        )

        self.assertRedirects(
            response,
            reverse("educators:teacher_dashboard"),
            fetch_redirect_response=False,
        )
        self.assertEqual(
            self.client.get(reverse("educators:teacher_activity_kanban")).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse("educators:guardian_activity_inbox")).status_code,
            200,
        )

    def test_guardian_cannot_submit_activity_for_unlinked_child(self):
        self.client.force_login(self.guardian_user)

        response = self.client.post(
            reverse("user_accounts:submit_guardian_activity"),
            {
                "learner": self.other_child.pk,
                "title": "Atividade indevida",
                "description": "Não deve ser aceita.",
                "activity_date": "2026-12-15",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            self.guardian.activity_submissions.filter(
                title="Atividade indevida"
            ).exists()
        )


class AdminUserCreationTests(TestCase):
    def test_staff_cannot_create_superuser_account_through_admin(self):
        staff_user = User.objects.create_user(
            email="staff@example.com",
            password="staff-password",
            is_staff=True,
        )
        staff_user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="user_accounts",
                codename="add_user",
            ),
            Permission.objects.get(
                content_type__app_label="user_accounts",
                codename="change_user",
            ),
        )
        self.assertTrue(staff_user.is_active)
        self.assertTrue(staff_user.is_staff)
        self.assertTrue(staff_user.has_perm("user_accounts.add_user"))
        self.client.force_login(staff_user)

        add_url = reverse("admin:user_accounts_user_add")
        add_page = self.client.get(add_url)
        self.assertEqual(add_page.status_code, 200)
        self.assertNotContains(add_page, 'name="is_staff"')
        self.assertNotContains(add_page, 'name="is_superuser"')

        self.client.post(
            add_url,
            {
                "email": "attacker-created@example.com",
                "role": User.Role.ADMIN,
                "is_staff": "on",
                "is_active": "on",
                "is_superuser": "on",
                "password1": "Strong!AdminPassword-984",
                "password2": "Strong!AdminPassword-984",
            },
        )

        created_user = User.objects.get(email="attacker-created@example.com")
        self.assertFalse(created_user.is_superuser)
        self.assertFalse(created_user.is_staff)

    def test_staff_cannot_edit_existing_staff_users(self):
        staff_user = User.objects.create_user(
            email="staff@example.com",
            password="staff-password",
            is_staff=True,
        )
        staff_user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="user_accounts",
                codename="change_user",
            )
        )
        protected_user = User.objects.create_superuser(
            email="protected@example.com",
            password="protected-password",
        )
        self.client.force_login(staff_user)

        response = self.client.get(
            reverse("admin:user_accounts_user_change", args=[protected_user.pk])
        )

        self.assertEqual(response.status_code, 302)

    def test_director_user_creation_accepts_a_profile_photo(self):
        image_buffer = BytesIO()
        Image.new("RGB", (2, 2), color="blue").save(image_buffer, format="PNG")
        image = SimpleUploadedFile(
            "director.png",
            image_buffer.getvalue(),
            content_type="image/png",
        )

        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            admin_user = User.objects.create_superuser(
                email="photo-form-admin@example.com",
                password="admin-password",
            )
            self.client.force_login(admin_user)
            add_page = self.client.get(reverse("admin:user_accounts_user_add"))
            self.assertContains(add_page, 'name="photo"')

            form = AdminUserCreationForm(
                data={
                    "email": "director-photo@example.com",
                    "first_name": "Diretora",
                    "last_name": "Silva",
                    "role": User.Role.ADMIN,
                    "is_staff": "on",
                    "is_active": "on",
                    "is_superuser": "on",
                    "password1": "Strong!DirectorPassword-984",
                    "password2": "Strong!DirectorPassword-984",
                },
                files={"photo": image},
            )

            self.assertTrue(form.is_valid(), form.errors)
            admin_user = form.save()

            self.assertTrue(admin_user.photo)
            self.assertTrue(admin_user.photo.storage.exists(admin_user.photo.name))
