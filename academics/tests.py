from io import BytesIO
from tempfile import TemporaryDirectory

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.forms import ModelChoiceField
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from academics.models import AttendanceRecord
from educators.models import TeacherProfile
from learners.models import Learner
from school_data.models import (
    Classroom,
    ClassroomSubject,
    Collaborator,
    Enrollment,
    School,
    SupportNeed,
    Subject,
)
from user_accounts.models import User


class BlankChoiceLocalizationTests(TestCase):
    def test_default_model_choice_label_is_portuguese(self):
        field = ModelChoiceField(queryset=Classroom.objects.all())

        self.assertEqual(field.empty_label, "Selecione uma opção")


class VirtualRollCallTests(TestCase):
    def setUp(self):
        self.teacher_user = User.objects.create_user(
            email="teacher@example.com",
            password="teacher-password",
            role=User.Role.TEACHER,
        )
        self.teacher = TeacherProfile.objects.create(user=self.teacher_user)
        self.subject = Subject.objects.create(name="Matemática")
        self.school = School.objects.create(name="Escola de teste")
        self.classroom = Classroom.objects.create(
            name="Turma A",
            school=self.school,
            grade="4º ano",
            school_year=2026,
        )
        assignment = ClassroomSubject.objects.create(
            classroom=self.classroom,
            subject=self.subject,
        )
        assignment.teachers.add(self.teacher)
        self.learner = Learner.objects.create(
            name="Ana Silva",
            level=Learner.Level.ELEMENTARY_I,
            grade="4º ano",
        )
        Enrollment.objects.create(
            classroom=self.classroom,
            learner=self.learner,
        )

    def test_teacher_can_record_and_revise_attendance_for_assigned_class(self):
        self.client.force_login(self.teacher_user)
        call_url = reverse("educators:virtual_roll_call")
        page = self.client.get(call_url)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Ana Silva")

        response = self.client.post(
            call_url,
            {
                "classroom": self.classroom.pk,
                "attendance_date": "2026-12-15",
                f"status_{self.learner.pk}": AttendanceRecord.Status.ABSENT,
            },
        )

        self.assertRedirects(
            response,
            f"{call_url}?classroom={self.classroom.pk}&attendance_date=2026-12-15",
            fetch_redirect_response=False,
        )
        record = AttendanceRecord.objects.get(
            classroom=self.classroom,
            learner=self.learner,
            attendance_date="2026-12-15",
        )
        self.assertEqual(record.status, AttendanceRecord.Status.ABSENT)

        self.client.post(
            call_url,
            {
                "classroom": self.classroom.pk,
                "attendance_date": "2026-12-15",
                f"status_{self.learner.pk}": AttendanceRecord.Status.PRESENT,
            },
        )
        record.refresh_from_db()
        self.assertEqual(record.status, AttendanceRecord.Status.PRESENT)
        self.assertEqual(AttendanceRecord.objects.count(), 1)

    def test_teacher_cannot_take_attendance_for_unassigned_class(self):
        other_classroom = Classroom.objects.create(
            name="Turma B",
            grade="5º ano",
            school_year=2026,
        )
        other_learner = Learner.objects.create(
            name="Bruno Souza",
            level=Learner.Level.ELEMENTARY_I,
            grade="5º ano",
        )
        Enrollment.objects.create(
            classroom=other_classroom,
            learner=other_learner,
        )
        self.client.force_login(self.teacher_user)

        self.client.post(
            reverse("educators:virtual_roll_call"),
            {
                "classroom": other_classroom.pk,
                "attendance_date": "2026-12-15",
                f"status_{other_learner.pk}": AttendanceRecord.Status.PRESENT,
            },
        )

        self.assertFalse(AttendanceRecord.objects.exists())

    def test_active_enrollment_keeps_learner_classroom_fields_in_sync(self):
        self.learner.refresh_from_db()

        self.assertEqual(self.learner.classroom, self.classroom.name)
        self.assertEqual(self.learner.grade, self.classroom.grade)

    def test_learner_cannot_have_two_active_enrollments(self):
        other_classroom = Classroom.objects.create(
            name="Turma duplicada",
            grade="5º ano",
            school_year=2026,
        )
        enrollment = Enrollment(
            learner=self.learner,
            classroom=other_classroom,
            status=Enrollment.Status.ACTIVE,
        )

        with self.assertRaises(ValidationError):
            enrollment.full_clean()

    def test_classroom_management_saves_subject_and_teacher_through_inline(self):
        admin_user = User.objects.create_superuser(
            email="classroom-admin@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)
        url = reverse(
            "academics:management_model_list",
            args=("school_data", "classroom"),
        )

        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Disciplinas e professores responsáveis")
        self.assertContains(page, "Educação infantil")
        self.assertContains(page, "8º ano")
        self.assertContains(page, "Manhã")
        self.assertContains(page, "Tarde")

        response = self.client.post(url, {
            "name": "Turma pelo formulário",
            "school": self.school.pk,
            "grade": "4º ano",
            "school_year": 2026,
            "shift": Classroom.Shift.MORNING,
            "capacity": 20,
            "is_active": "on",
            "subjects-TOTAL_FORMS": 1,
            "subjects-INITIAL_FORMS": 0,
            "subjects-MIN_NUM_FORMS": 0,
            "subjects-MAX_NUM_FORMS": 1000,
            "subjects-0-subject": self.subject.pk,
            "subjects-0-teachers": [self.teacher.pk],
        })

        self.assertRedirects(response, url)
        classroom = Classroom.objects.get(name="Turma pelo formulário")
        assignment = ClassroomSubject.objects.get(
            classroom=classroom,
            subject=self.subject,
        )
        self.assertEqual(list(assignment.teachers.all()), [self.teacher])

        edit_url = reverse(
            "academics:management_model_edit",
            args=("school_data", "classroom", classroom.pk),
        )
        edited = self.client.post(edit_url, {
            "name": classroom.name,
            "school": self.school.pk,
            "grade": classroom.grade,
            "school_year": classroom.school_year,
            "shift": classroom.shift,
            "capacity": classroom.capacity,
            "is_active": "on",
            "subjects-TOTAL_FORMS": 1,
            "subjects-INITIAL_FORMS": 1,
            "subjects-MIN_NUM_FORMS": 0,
            "subjects-MAX_NUM_FORMS": 1000,
            "subjects-0-id": assignment.pk,
            "subjects-0-subject": self.subject.pk,
            "subjects-0-teachers": [self.teacher.pk],
        })
        self.assertRedirects(edited, url)
        assignment.refresh_from_db()
        self.assertEqual(list(assignment.teachers.all()), [self.teacher])

    def test_classroom_management_rejects_duplicate_subject_rows(self):
        admin_user = User.objects.create_superuser(
            email="classroom-admin@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)
        url = reverse(
            "academics:management_model_list",
            args=("school_data", "classroom"),
        )

        response = self.client.post(url, {
            "name": "Turma com duplicidade",
            "school": self.school.pk,
            "grade": "4º ano",
            "school_year": 2026,
            "shift": Classroom.Shift.MORNING,
            "capacity": 20,
            "is_active": "on",
            "subjects-TOTAL_FORMS": 2,
            "subjects-INITIAL_FORMS": 0,
            "subjects-MIN_NUM_FORMS": 0,
            "subjects-MAX_NUM_FORMS": 1000,
            "subjects-0-subject": self.subject.pk,
            "subjects-0-teachers": [self.teacher.pk],
            "subjects-1-subject": self.subject.pk,
            "subjects-1-teachers": [self.teacher.pk],
        })

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Classroom.objects.filter(name="Turma com duplicidade").exists())

    def test_director_can_edit_attendance_for_any_active_class(self):
        other_classroom = Classroom.objects.create(
            name="Turma B",
            grade="5º ano",
            school_year=2026,
        )
        other_learner = Learner.objects.create(
            name="Bruno Souza",
            level=Learner.Level.ELEMENTARY_I,
            grade="5º ano",
        )
        Enrollment.objects.create(classroom=other_classroom, learner=other_learner)
        record = AttendanceRecord.objects.create(
            classroom=other_classroom,
            learner=other_learner,
            attendance_date="2026-12-15",
            status=AttendanceRecord.Status.ABSENT,
            recorded_by=self.teacher,
        )
        director = User.objects.create_superuser(
            email="director@example.com",
            password="director-password",
        )
        self.client.force_login(director)
        call_url = reverse("educators:virtual_roll_call")

        page = self.client.get(
            call_url,
            {"classroom": other_classroom.pk, "attendance_date": "2026-12-15"},
        )

        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Chamada dos professores")
        self.assertContains(page, "Bruno Souza")
        self.assertContains(page, "data-admin-sidebar")
        self.assertContains(page, 'value="2026-12-15"')

        response = self.client.post(
            call_url,
            {
                "classroom": other_classroom.pk,
                "attendance_date": "2026-12-15",
                f"status_{other_learner.pk}": AttendanceRecord.Status.PRESENT,
            },
        )

        self.assertRedirects(
            response,
            f"{call_url}?classroom={other_classroom.pk}&attendance_date=2026-12-15&mode=director",
            fetch_redirect_response=False,
        )
        record.refresh_from_db()
        self.assertEqual(record.status, AttendanceRecord.Status.PRESENT)
        self.assertEqual(record.recorded_by, self.teacher)
        self.assertEqual(AttendanceRecord.objects.count(), 1)

    def test_non_teacher_and_non_director_cannot_open_roll_call(self):
        guardian = User.objects.create_user(
            email="family@example.com",
            password="family-password",
            role=User.Role.GUARDIAN,
        )
        self.client.force_login(guardian)

        response = self.client.get(reverse("educators:virtual_roll_call"))

        self.assertEqual(response.status_code, 403)

    def test_admin_can_review_class_attendance(self):
        AttendanceRecord.objects.create(
            classroom=self.classroom,
            learner=self.learner,
            attendance_date="2026-12-15",
            status=AttendanceRecord.Status.ABSENT,
            recorded_by=self.teacher,
        )
        admin_user = User.objects.create_superuser(
            email="owner@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)

        response = self.client.get(
            reverse("academics:attendance_overview"),
            {"attendance_date": "2026-12-15"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Turma A")
        self.assertContains(response, "Ana Silva")
        self.assertContains(response, "Ausente")
        self.assertContains(response, 'value="2026-12-15"')


class OwnerDashboardTests(TestCase):
    def test_administrator_login_and_logout(self):
        admin_user = User.objects.create_superuser(
            email="login-owner@example.com",
            password="admin-password",
        )

        login = self.client.post(
            reverse("academics:admin_login"),
            {"username": admin_user.email, "password": "admin-password"},
        )
        self.assertRedirects(
            login,
            reverse("academics:admin_dashboard"),
            fetch_redirect_response=False,
        )
        logout = self.client.post(reverse("academics:admin_logout"))
        self.assertRedirects(
            logout,
            reverse("academics:admin_login"),
            fetch_redirect_response=False,
        )

    def test_dashboard_redirects_anonymous_users_to_restricted_login(self):
        response = self.client.get(reverse("academics:admin_dashboard"))

        self.assertRedirects(
            response,
            f"{reverse('academics:admin_login')}?next={reverse('academics:admin_dashboard')}",
            fetch_redirect_response=False,
        )

    def test_superuser_can_open_dashboard_and_its_navigation(self):
        admin_user = User.objects.create_superuser(
            email="owner@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse("academics:admin_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bem-vinda ao seu painel de gestão escolar")
        self.assertContains(response, "Acesso rápido")
        self.assertNotContains(response, "Juntos pelo aprendizado!")
        self.assertContains(response, 'data-admin-menu-toggle')
        self.assertContains(response, 'data-admin-sidebar')
        self.assertContains(response, "js/admin-menu.js")
        self.assertContains(response, 'data-theme-toggle')
        self.assertContains(response, 'class="admin-sidebar-actions"')
        response_html = response.content.decode()
        sidebar_end = response_html.index("</aside>")
        self.assertLess(response_html.index("data-theme-toggle"), sidebar_end)
        self.assertLess(response_html.index(">Sair</button>"), sidebar_end)
        for section in ("Visão geral", "Cadastros", "Acompanhamento", "Sistema"):
            self.assertContains(response, section)
        for item in (
            "Alunos",
            "Professores",
            "Responsáveis",
            "Colaboradores",
            "Cadastrar colaborador",
            "Escolas",
            "Turmas",
            "Relatórios",
            "Configurações",
            "Chamada dos professores",
            "Consultar frequência",
        ):
            self.assertContains(response, item)
        self.assertContains(response, reverse("educators:virtual_roll_call"))
        self.assertContains(
            response,
            reverse(
                "academics:management_model_list",
                args=("school_data", "collaborator"),
            ),
        )
        self.assertContains(response, reverse("academics:attendance_overview"))

    def test_monthly_summary_management_page_loads(self):
        admin_user = User.objects.create_superuser(
            email="owner@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)

        response = self.client.get(
            reverse(
                "academics:management_model_list",
                args=["school_operations", "monthlysummary"],
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Resumos mensais")

    def test_every_management_menu_registration_route_loads(self):
        admin_user = User.objects.create_superuser(
            email="menu-admin@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)
        registrations = (
            ("learners", "learner"),
            ("learners", "guardian"),
            ("educators", "teacherprofile"),
            ("school_data", "school"),
            ("school_data", "collaborator"),
            ("school_data", "classroom"),
            ("learning_tasks", "learningactivity"),
            ("school_services", "studentprogress"),
            ("school_services", "financialentry"),
            ("school_services", "scheduleevent"),
            ("school_services", "schoolnotice"),
            ("school_services", "studentdocument"),
            ("school_services", "participationcertificate"),
            ("school_operations", "authorizedpickup"),
            ("school_operations", "meetingrequest"),
            ("school_operations", "activityauthorization"),
            ("school_operations", "monthlysummary"),
            ("school_operations", "preenrollmentrequest"),
            ("school_operations", "waitinglistentry"),
            ("school_operations", "schoolmaterial"),
            ("school_operations", "materialmovement"),
            ("school_operations", "paymentreceipt"),
            ("school_operations", "auditevent"),
            ("school_operations", "deletedrecord"),
        )

        for app_label, model_name in registrations:
            with self.subTest(model=f"{app_label}.{model_name}"):
                response = self.client.get(
                    reverse(
                        "academics:management_model_list",
                        args=(app_label, model_name),
                    )
                )
                self.assertEqual(response.status_code, 200)

    def test_classroom_management_filters_by_school_and_class(self):
        admin_user = User.objects.create_superuser(
            email="class-filter-admin@example.com",
            password="admin-password",
        )
        school = School.objects.create(name="Escola principal")
        classroom = Classroom.objects.create(
            name="Turma da escola principal",
            school=school,
            grade="4º ano",
            school_year=2026,
        )
        other_school = School.objects.create(name="Outra escola")
        other_classroom = Classroom.objects.create(
            name="Turma de outra escola",
            school=other_school,
            grade="5º ano",
            school_year=2026,
        )
        self.client.force_login(admin_user)
        url = reverse(
            "academics:management_model_list",
            args=("school_data", "classroom"),
        )

        school_filtered = self.client.get(url, {"school": school.pk})
        self.assertEqual(school_filtered.status_code, 200)
        self.assertEqual(
            list(school_filtered.context["object_list"]),
            [classroom],
        )

        class_filtered = self.client.get(
            url,
            {"school": other_school.pk, "classroom": other_classroom.pk},
        )
        self.assertEqual(class_filtered.status_code, 200)
        self.assertEqual(
            list(class_filtered.context["object_list"]),
            [other_classroom],
        )

    def test_administration_can_register_non_teacher_collaborators(self):
        admin_user = User.objects.create_superuser(
            email="collaborator-admin@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)
        url = reverse(
            "academics:management_model_list",
            args=("school_data", "collaborator"),
        )

        response = self.client.post(
            url,
            {
                "name": "João da Silva",
                "job_title": "Secretário",
                "phone": "85988887777",
                "email": "joao@example.com",
                "hire_date": "",
                "status": Collaborator.Status.ACTIVE,
                "notes": "",
            },
        )

        self.assertRedirects(response, url)
        collaborator = Collaborator.objects.get(email="joao@example.com")
        self.assertEqual(collaborator.job_title, "Secretário")

    def test_learner_management_filters_by_support_need(self):
        admin_user = User.objects.create_superuser(
            email="support-filter-admin@example.com",
            password="admin-password",
        )
        support_need = SupportNeed.objects.get(code="TEA")
        learner = Learner.objects.create(
            name="Aluno com apoio",
            level=Learner.Level.ELEMENTARY_I,
        )
        learner.support_needs.add(support_need)
        Learner.objects.create(
            name="Aluno sem essa necessidade",
            level=Learner.Level.ELEMENTARY_I,
        )
        self.client.force_login(admin_user)
        url = reverse(
            "academics:management_model_list",
            args=("learners", "learner"),
        )

        page = self.client.get(url, {"support_need": support_need.pk})

        self.assertEqual(page.status_code, 200)
        self.assertEqual(list(page.context["object_list"]), [learner])
        self.assertContains(page, support_need.name)

    def test_learner_management_creates_edits_and_archives_without_deleting_history(self):
        admin_user = User.objects.create_superuser(
            email="learner-admin@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)
        list_url = reverse(
            "academics:management_model_list",
            args=("learners", "learner"),
        )
        form_data = {
            "name": "Aluno de auditoria",
            "level": Learner.Level.ELEMENTARY_I,
            "grade": "4º ano",
            "classroom": "Turma A",
            "status": Learner.Status.ACTIVE,
        }

        created = self.client.post(list_url, form_data)
        self.assertRedirects(created, list_url)
        learner = Learner.objects.get(name="Aluno de auditoria")
        self.assertTrue(learner.code)

        edit_url = reverse(
            "academics:management_model_edit",
            args=("learners", "learner", learner.pk),
        )
        form_data["name"] = "Aluno editado"
        edited = self.client.post(edit_url, form_data)
        self.assertRedirects(edited, list_url)
        learner.refresh_from_db()
        self.assertEqual(learner.name, "Aluno editado")

        archived = self.client.post(edit_url, {"delete": "1"})
        self.assertRedirects(archived, list_url)
        learner.refresh_from_db()
        self.assertEqual(learner.status, Learner.Status.INACTIVE)
        self.assertTrue(learner.code_history.exists())

    def test_teacher_profile_management_creates_and_edits_profile(self):
        admin_user = User.objects.create_superuser(
            email="teacher-admin@example.com",
            password="admin-password",
        )
        teacher_user = User.objects.create_user(
            email="new-teacher@example.com",
            password="teacher-password",
            role=User.Role.TEACHER,
        )
        self.client.force_login(admin_user)
        list_url = reverse(
            "academics:management_model_list",
            args=("educators", "teacherprofile"),
        )

        created = self.client.post(list_url, {
            "user": teacher_user.pk,
            "phone": "85999990000",
            "status": TeacherProfile.Status.ACTIVE,
            "notes": "",
        })
        self.assertRedirects(created, list_url)
        profile = TeacherProfile.objects.get(user=teacher_user)
        self.assertEqual(profile.phone, "85999990000")

        edit_url = reverse(
            "academics:management_model_edit",
            args=("educators", "teacherprofile", profile.pk),
        )
        edited = self.client.post(edit_url, {
            "user": teacher_user.pk,
            "phone": "85999991111",
            "status": TeacherProfile.Status.ACTIVE,
            "notes": "Atualizado",
        })
        self.assertRedirects(edited, list_url)
        profile.refresh_from_db()
        self.assertEqual(profile.phone, "85999991111")

    def test_teacher_and_learner_creation_forms_accept_profile_photos(self):
        admin_user = User.objects.create_superuser(
            email="photo-admin@example.com",
            password="admin-password",
        )
        teacher_user = User.objects.create_user(
            email="photo-teacher@example.com",
            password="teacher-password",
            role=User.Role.TEACHER,
        )
        self.client.force_login(admin_user)

        def image_upload(filename):
            image_buffer = BytesIO()
            Image.new("RGB", (2, 2), color="blue").save(image_buffer, format="PNG")
            return SimpleUploadedFile(
                filename,
                image_buffer.getvalue(),
                content_type="image/png",
            )

        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            teacher_url = reverse(
                "academics:management_model_list",
                args=("educators", "teacherprofile"),
            )
            self.assertContains(self.client.get(teacher_url), 'name="photo"')
            teacher_response = self.client.post(
                teacher_url,
                {
                    "user": teacher_user.pk,
                    "photo": image_upload("teacher.png"),
                    "phone": "85999990000",
                    "status": TeacherProfile.Status.ACTIVE,
                    "notes": "",
                },
            )
            self.assertRedirects(teacher_response, teacher_url)
            teacher_profile = TeacherProfile.objects.get(user=teacher_user)
            self.assertTrue(teacher_profile.photo)
            self.assertTrue(teacher_profile.photo.storage.exists(teacher_profile.photo.name))

            learner_url = reverse(
                "academics:management_model_list",
                args=("learners", "learner"),
            )
            self.assertContains(self.client.get(learner_url), 'name="photo"')
            learner_response = self.client.post(
                learner_url,
                {
                    "name": "Aluno com foto",
                    "photo": image_upload("learner.png"),
                    "level": Learner.Level.ELEMENTARY_I,
                    "grade": "4º ano",
                    "classroom": "Turma A",
                    "status": Learner.Status.ACTIVE,
                },
            )
            self.assertRedirects(learner_response, learner_url)
            learner = Learner.objects.get(name="Aluno com foto")
            self.assertTrue(learner.photo)
            self.assertTrue(learner.photo.storage.exists(learner.photo.name))

    def test_non_superuser_cannot_open_restricted_login_or_dashboard(self):
        regular_user = User.objects.create_user(
            email="family@example.com",
            password="family-password",
            role=User.Role.GUARDIAN,
        )
        login_response = self.client.post(
            reverse("academics:admin_login"),
            {"username": regular_user.email, "password": "family-password"},
        )
        self.assertEqual(login_response.status_code, 200)
        self.assertContains(login_response, "restrita à administração")

        self.client.force_login(regular_user)
        dashboard_response = self.client.get(reverse("academics:admin_dashboard"))
        self.assertEqual(dashboard_response.status_code, 403)
