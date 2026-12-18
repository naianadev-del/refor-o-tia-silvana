import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from educators.models import TeacherProfile
from user_accounts.models import User


class AreaSelectionTests(TestCase):
    def test_area_selection_offers_all_four_login_destinations(self):
        response = self.client.get(reverse("area_selection"))

        self.assertEqual(response.status_code, 200)
        for area in ("Família", "Professor", "Diretora", "Admin"):
            self.assertContains(response, area)
        for route in (
            "user_accounts:guardian_login",
            "educators:teacher_login",
            "academics:admin_login",
            "admin:index",
        ):
            self.assertContains(response, reverse(route))

    def test_role_login_pages_link_back_to_area_selection(self):
        for route in (
            "user_accounts:guardian_login",
            "educators:teacher_login",
            "academics:admin_login",
        ):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, reverse("area_selection"))

    def test_homepage_links_to_the_pwa_manifest_and_install_script(self):
        response = self.client.get(reverse("area_selection"))

        self.assertContains(response, reverse("web_manifest"))
        self.assertContains(response, "js/pwa.js")
        self.assertContains(response, 'data-install-app')

    def test_manifest_declares_standalone_display_and_required_icons(self):
        response = self.client.get(reverse("web_manifest"))

        self.assertEqual(response.status_code, 200)
        manifest = json.loads(b"".join(response.streaming_content))
        self.assertEqual(manifest["display"], "standalone")
        icon_sizes = {icon["sizes"] for icon in manifest["icons"]}
        self.assertIn("192x192", icon_sizes)
        self.assertIn("512x512", icon_sizes)
        self.assertIn("maskable", {icon["purpose"] for icon in manifest["icons"]})
        for icon in manifest["icons"]:
            icon_path = settings.BASE_DIR / "static" / Path(icon["src"]).relative_to("/static/")
            self.assertTrue(icon_path.is_file(), icon["src"])

    def test_service_worker_is_available_at_the_site_root(self):
        response = self.client.get(reverse("service_worker"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Service-Worker-Allowed"], "/")
        worker = b"".join(response.streaming_content)
        self.assertIn(b"addEventListener", worker)
        self.assertIn(b"caches.delete", worker)
        self.assertIn(b'cache.add("/offline/")', worker)
        self.assertIn(b'caches.match("/offline/"', worker)
        self.assertIn(b'request.mode !== "navigate"', worker)
        self.assertNotIn(b"cache.put(request", worker)

    def test_offline_page_is_public_and_explains_that_data_needs_internet(self):
        response = self.client.get(reverse("offline_page"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertContains(response, "Você está sem conexão")
        self.assertContains(response, "os dados dos alunos não são guardados")

    def test_project_zip_download_is_sent_as_an_attachment(self):
        admin_user = User.objects.create_superuser(
            email="zip-admin@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse("download_project"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/zip")
        self.assertEqual(
            response["Content-Disposition"],
            'attachment; filename="REFORCO_TIA_SILVANA.zip"',
        )
        with ZipFile(BytesIO(response.content)) as archive:
            names = archive.namelist()
        self.assertTrue(any(name.endswith("/config/settings.py") for name in names))
        self.assertFalse(any(name.endswith("db.sqlite3") for name in names))
        self.assertFalse(any(Path(name).name.lower().startswith(".env") for name in names))
        response.close()

    def test_project_zip_download_is_restricted_to_administrators(self):
        url = reverse("download_project")

        anonymous_response = self.client.get(url)
        self.assertEqual(anonymous_response.status_code, 302)
        self.assertIn(reverse("academics:admin_login"), anonymous_response["Location"])

        staff_user = User.objects.create_user(
            email="zip-staff@example.com",
            password="staff-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)

        self.assertEqual(self.client.get(url).status_code, 403)

    @override_settings(MAX_REQUEST_BODY_SIZE=1)
    def test_oversized_request_body_is_rejected(self):
        response = self.client.post(reverse("area_selection"), {"campo": "valor"})

        self.assertEqual(response.status_code, 413)

    def test_private_media_requires_authentication(self):
        response = self.client.get("/media/documentos/privado.pdf")

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("area_selection"), response["Location"])

    def test_django_admin_uses_branded_responsive_layout(self):
        admin_user = User.objects.create_superuser(
            email="admin@example.com",
            password="admin-password",
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "css/admin-responsive.css")
        self.assertContains(response, "tia-silvana-logo.png")
        self.assertContains(response, "Reforço Escolar da Tia Silvana")
        self.assertContains(response, "Professores")
        self.assertNotContains(response, "Educators")


class ProfilePhotoAccessTests(TestCase):
    def test_profile_photos_are_downloadable_only_by_the_owner_or_administrator(self):
        image_buffer = BytesIO()
        Image.new("RGB", (2, 2), color="blue").save(image_buffer, format="PNG")

        def image_upload(filename):
            return SimpleUploadedFile(
                filename,
                image_buffer.getvalue(),
                content_type="image/png",
            )

        teacher = User.objects.create_user(
            email="photo-teacher@example.com",
            password="teacher-password",
            role=User.Role.TEACHER,
        )
        profile = TeacherProfile.objects.create(user=teacher)
        other_user = User.objects.create_user(
            email="other@example.com",
            password="other-password",
            role=User.Role.TEACHER,
        )
        admin_user = User.objects.create_superuser(
            email="photo-admin@example.com",
            password="admin-password",
        )

        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            profile.photo.save("teacher.png", image_upload("teacher.png"), save=True)
            teacher.photo.save(
                "account.png",
                image_upload("account.png"),
                save=True,
            )

            teacher_photo_url = reverse(
                "protected_media",
                kwargs={"file_path": profile.photo.name},
            )
            account_photo_url = reverse(
                "protected_media",
                kwargs={"file_path": teacher.photo.name},
            )

            self.client.force_login(teacher)
            own_profile_photo = self.client.get(teacher_photo_url)
            own_account_photo = self.client.get(account_photo_url)
            self.assertEqual(own_profile_photo.status_code, 200)
            self.assertEqual(own_account_photo.status_code, 200)
            self.assertTrue(own_profile_photo["Content-Type"].startswith("image/"))
            self.assertNotIn("attachment", own_profile_photo["Content-Disposition"])
            own_profile_photo.close()
            own_account_photo.close()

            self.client.force_login(other_user)
            self.assertEqual(self.client.get(teacher_photo_url).status_code, 404)
            self.assertEqual(self.client.get(account_photo_url).status_code, 404)

            self.client.force_login(admin_user)
            admin_photo_access = self.client.get(teacher_photo_url)
            self.assertEqual(admin_photo_access.status_code, 200)
            admin_photo_access.close()
