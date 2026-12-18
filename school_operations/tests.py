from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from school_data.models import School, SupportNeed
from school_operations.models import PreEnrollmentRequest
from user_accounts.models import User


class AdministratorFamilyAreaTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="admin@example.com",
            password="admin-password",
        )
        self.client.force_login(self.admin)

    def test_admin_can_view_all_family_requests_without_submitting_as_a_guardian(self):
        response = self.client.get(reverse("school_operations:family_requests"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Consulta administrativa")
        self.assertNotContains(response, "Solicitar reunião")

    def test_admin_cannot_submit_family_request_as_a_guardian(self):
        response = self.client.post(reverse("school_operations:family_requests"))

        self.assertEqual(response.status_code, 403)


class PreEnrollmentTests(TestCase):
    def setUp(self):
        self.school = School.objects.create(name="Colégio Central")
        self.support_need = SupportNeed.objects.get(code="TEA")
        self.other_support_need = SupportNeed.objects.get(code="TDAH")

    def test_public_form_collects_student_school_support_and_guardian_details(self):
        form_page = self.client.get(reverse("school_operations:pre_enrollment"))
        self.assertEqual(form_page.status_code, 200)
        self.assertContains(form_page, "Educação infantil")
        self.assertContains(form_page, "8º ano")
        self.assertContains(form_page, "Manhã")
        self.assertContains(form_page, "Tarde")
        self.assertContains(form_page, self.support_need.name)
        for field in (
            "Colégio cadastrado",
            "Outro colégio",
            "Deficiência/necessidades de apoio",
            "Endereço completo do responsável",
            "Telefone",
            "Nome do responsável financeiro",
            "Grau de parentesco com o aluno",
            "Forma de pagamento",
        ):
            with self.subTest(field=field):
                self.assertContains(form_page, field)

        response = self.client.post(
            reverse("school_operations:pre_enrollment"),
            {
                "student_name": "Ana Souza",
                "birth_date": "2017-05-10",
                "grade": "4º ano",
                "school": self.school.pk,
                "other_school": "",
                "support_needs": [
                    self.support_need.pk,
                    self.other_support_need.pk,
                ],
                "support_needs_notes": "Precisa de apoio na leitura.",
                "guardian_name": "Maria Souza",
                "guardian_address": "Rua das Flores, 123, Centro, Fortaleza - CE",
                "phone": "85999999999",
                "email": "maria@example.com",
                "financial_responsible_name": "Maria Souza",
                "financial_responsible_relationship": "Mãe",
                "payment_method": "PIX",
                "desired_shift": "Manhã",
                "notes": "",
                "privacy_consent": "on",
            },
        )

        self.assertRedirects(
            response,
            reverse("school_operations:pre_enrollment"),
        )
        request = PreEnrollmentRequest.objects.get(student_name="Ana Souza")
        self.assertEqual(request.school, self.school)
        self.assertEqual(
            list(request.support_needs.all()),
            [self.support_need, self.other_support_need],
        )
        self.assertEqual(request.support_needs_notes, "Precisa de apoio na leitura.")
        self.assertEqual(request.guardian_address, "Rua das Flores, 123, Centro, Fortaleza - CE")
        self.assertEqual(request.phone, "85999999999")
        self.assertEqual(request.financial_responsible_name, "Maria Souza")
        self.assertEqual(request.financial_responsible_relationship, "Mãe")
        self.assertEqual(request.payment_method, PreEnrollmentRequest.PaymentMethod.PIX)

    def test_pre_enrollment_accepts_a_school_not_yet_registered(self):
        response = self.client.post(
            reverse("school_operations:pre_enrollment"),
            {
                "student_name": "Bruno Souza",
                "birth_date": "",
                "grade": "Educação infantil",
                "school": "",
                "other_school": "Escola Municipal Nova",
                "support_needs_notes": "",
                "guardian_name": "João Souza",
                "guardian_address": "Av. Brasil, 50",
                "phone": "85988887777",
                "email": "",
                "financial_responsible_name": "João Souza",
                "financial_responsible_relationship": "Pai",
                "payment_method": "TO_BE_DEFINED",
                "desired_shift": "",
                "notes": "",
                "privacy_consent": "on",
            },
        )

        self.assertRedirects(
            response,
            reverse("school_operations:pre_enrollment"),
        )
        request = PreEnrollmentRequest.objects.get(student_name="Bruno Souza")
        self.assertIsNone(request.school)
        self.assertEqual(request.other_school, "Escola Municipal Nova")
        self.assertEqual(request.grade, "Educação infantil")
        self.assertFalse(request.support_needs.exists())

    def test_pre_enrollment_requires_financial_responsible_and_payment_details(self):
        response = self.client.post(
            reverse("school_operations:pre_enrollment"),
            {
                "student_name": "Bia Souza",
                "guardian_name": "Ana Souza",
                "phone": "85988887777",
                "financial_responsible_name": "",
                "financial_responsible_relationship": "",
                "payment_method": "",
                "privacy_consent": "on",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            PreEnrollmentRequest.objects.filter(student_name="Bia Souza").exists()
        )

    def test_admin_staff_cannot_view_or_change_pre_enrollment_support_needs(self):
        request = PreEnrollmentRequest.objects.create(
            student_name="Carla Silva",
            guardian_name="Ana Silva",
            phone="85977776666",
            support_needs_notes="Informação de apoio confidencial",
        )
        request.support_needs.add(self.support_need)
        staff_user = User.objects.create_user(
            email="staff-pre-enrollment@example.com",
            password="staff-password",
            is_staff=True,
        )
        staff_user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="school_operations",
                codename="change_preenrollmentrequest",
            )
        )
        self.client.force_login(staff_user)
        url = reverse(
            "admin:school_operations_preenrollmentrequest_change",
            args=(request.pk,),
        )

        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'name="support_needs"')
        self.assertNotContains(page, 'name="support_needs_notes"')
        self.assertNotContains(page, self.support_need.name)
        list_page = self.client.get(
            reverse("admin:school_operations_preenrollmentrequest_changelist")
        )
        self.assertEqual(list_page.status_code, 200)
        self.assertNotContains(list_page, self.support_need.name)

        self.client.post(
            url,
            {
                "student_name": request.student_name,
                "birth_date": "",
                "grade": "",
                "school": "",
                "other_school": "",
                "guardian_name": request.guardian_name,
                "guardian_address": "",
                "phone": request.phone,
                "email": "",
                "desired_shift": "",
                "notes": "",
                "privacy_consent": "on",
                "status": request.status,
                "support_needs": [self.support_need.pk],
                "support_needs_notes": "Alteração não autorizada",
                "_save": "Salvar",
            },
        )

        request.refresh_from_db()
        self.assertEqual(list(request.support_needs.all()), [self.support_need])
        self.assertEqual(
            request.support_needs_notes,
            "Informação de apoio confidencial",
        )

    def test_superuser_can_filter_pre_enrollments_by_support_need(self):
        request = PreEnrollmentRequest.objects.create(
            student_name="Joana Costa",
            guardian_name="Paula Costa",
            phone="85966665555",
        )
        request.support_needs.add(self.support_need)
        admin_user = User.objects.create_superuser(
            email="admin-support-filter@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)

        response = self.client.get(
            reverse("admin:school_operations_preenrollmentrequest_changelist")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.support_need.name)
