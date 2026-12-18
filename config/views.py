from io import BytesIO
from mimetypes import guess_type
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from user_accounts.access import is_school_admin


def area_selection(request):
    return render(request, "portal/area_selection.html")


@require_GET
def offline_page(request):
    response = render(request, "offline.html")
    response["Cache-Control"] = "no-store"
    return response


def web_manifest(request):
    manifest_path = settings.BASE_DIR / "static" / "manifest.webmanifest"
    if not manifest_path.is_file():
        raise Http404("Manifesto do aplicativo não encontrado.")
    return FileResponse(
        manifest_path.open("rb"),
        content_type="application/manifest+json",
    )


def service_worker(request):
    worker_path = settings.BASE_DIR / "static" / "service-worker.js"
    if not worker_path.is_file():
        raise Http404("Service worker não encontrado.")
    response = FileResponse(
        worker_path.open("rb"),
        content_type="application/javascript",
    )
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


def _teacher_can_access_learner(teacher, learner):
    return learner.teachers.filter(pk=teacher.pk).exists() or learner.enrollments.filter(
        status="ACTIVE",
        classroom__subject_assignments__teachers=teacher,
    ).exists()


def _guardian_can_access_learner(guardian, learner):
    return guardian.students.filter(pk=learner.pk).exists()


@login_required(login_url="area_selection")
@require_GET
def protected_media(request, file_path):
    from educators.access import active_teacher_profile_for
    from learning_tasks.models import (
        ActivityProgress,
        Assessment,
        GuardianActivitySubmission,
        LearningActivity,
    )
    from learners.models import Guardian, Learner
    from pedagogical_reports.models import PedagogicalReport
    from school_services.models import ParticipationCertificate, StudentDocument
    from educators.models import TeacherProfile
    from user_accounts.models import User

    user = request.user
    is_admin = user.is_active and user.is_staff and user.is_superuser
    teacher = active_teacher_profile_for(user)
    guardian = Guardian.objects.filter(user=user).first() if user.role == "GUARDIAN" else None
    permitted = is_admin
    file_exists = False
    is_profile_image = False

    learner = Learner.objects.filter(photo=file_path).first()
    if learner:
        file_exists = True
        is_profile_image = True
        permitted = permitted or (
            teacher is not None and _teacher_can_access_learner(teacher, learner)
        ) or (
            guardian is not None and _guardian_can_access_learner(guardian, learner)
        )

    teacher_profile = TeacherProfile.objects.filter(photo=file_path).first()
    if teacher_profile:
        file_exists = True
        is_profile_image = True
        permitted = permitted or teacher_profile.user_id == user.pk

    account_photo = User.objects.filter(photo=file_path).first()
    if account_photo:
        file_exists = True
        is_profile_image = True
        permitted = permitted or account_photo.pk == user.pk

    activity = LearningActivity.objects.filter(attachment=file_path).first()
    if activity:
        file_exists = True
        permitted = permitted or (teacher is not None and activity.teacher_id == teacher.pk)
        if guardian and activity.is_shared:
            permitted = permitted or activity.learners.filter(
                guardians__pk=guardian.pk
            ).exists() or activity.classrooms.filter(
                enrollments__learner__guardians__pk=guardian.pk,
                enrollments__status="ACTIVE",
            ).exists()

    progress = ActivityProgress.objects.filter(attachment=file_path).select_related(
        "activity", "learner"
    ).first()
    if progress:
        file_exists = True
        permitted = permitted or (
            teacher is not None and progress.activity.teacher_id == teacher.pk
        ) or (
            guardian is not None
            and progress.activity.is_shared
            and _guardian_can_access_learner(guardian, progress.learner)
        )

    submission = GuardianActivitySubmission.objects.filter(
        attachment=file_path
    ).select_related("guardian", "learner").first()
    if submission:
        file_exists = True
        permitted = permitted or (
            teacher is not None
            and _teacher_can_access_learner(teacher, submission.learner)
        ) or (
            guardian is not None and submission.guardian_id == guardian.pk
        )

    assessment = Assessment.objects.filter(attachment=file_path).first()
    if assessment:
        file_exists = True
        permitted = permitted or (
            teacher is not None and assessment.teacher_id == teacher.pk
        )

    report = PedagogicalReport.objects.filter(attachment=file_path).first()
    if report:
        file_exists = True
        permitted = permitted or (
            teacher is not None and report.teacher_id == teacher.pk
        )

    document = StudentDocument.objects.filter(file=file_path).select_related("learner").first()
    if document:
        file_exists = True
        permitted = permitted or (
            teacher is not None and _teacher_can_access_learner(teacher, document.learner)
        ) or (
            guardian is not None
            and document.visible_to_guardian
            and _guardian_can_access_learner(guardian, document.learner)
        )

    certificate = ParticipationCertificate.objects.filter(file=file_path).select_related(
        "learner"
    ).first()
    if certificate:
        file_exists = True
        permitted = permitted or (
            teacher is not None and _teacher_can_access_learner(teacher, certificate.learner)
        ) or (
            guardian is not None
            and _guardian_can_access_learner(guardian, certificate.learner)
        )

    if not file_exists or not permitted:
        raise Http404("Arquivo não encontrado.")
    try:
        file_handle = default_storage.open(file_path, "rb")
    except FileNotFoundError as error:
        raise Http404("Arquivo não encontrado.") from error

    image_content_type = guess_type(file_path)[0]
    serve_inline = is_profile_image and bool(
        image_content_type and image_content_type.startswith("image/")
    )
    response = FileResponse(
        file_handle,
        as_attachment=not serve_inline,
        content_type=(
            image_content_type if serve_inline else "application/octet-stream"
        ),
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required(login_url="academics:admin_login")
def download_project(request):
    """
    Gera o ZIP do código do projeto sob demanda.
    Arquivos locais, banco de dados, mídias e ambientes virtuais não são incluídos.
    """
    if not is_school_admin(request.user):
        raise PermissionDenied("Apenas a administração pode baixar o projeto.")

    excluded_dirs = {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        "staticfiles",
        "media",
        "backups",
        "credentials",
        "secrets",
        ".pytest_cache",
    }
    excluded_files = {
        "db.sqlite3",
    }
    excluded_suffixes = {".sqlite3", ".sqlite", ".db", ".pem", ".key", ".log"}

    archive_buffer = BytesIO()
    project_root = Path(settings.BASE_DIR)

    with ZipFile(archive_buffer, "w", compression=ZIP_DEFLATED) as archive:
        for file_path in project_root.rglob("*"):
            if not file_path.is_file():
                continue

            relative_path = file_path.relative_to(project_root)

            if any(part in excluded_dirs for part in relative_path.parts):
                continue
            if (
                file_path.name in excluded_files
                or file_path.name.lower().startswith(".env")
                or (
                    file_path.suffix.lower() == ".json"
                    and (
                        "service-account" in file_path.name.lower()
                        or file_path.name.lower().startswith("credentials")
                    )
                )
                or file_path.suffix.lower() in excluded_suffixes
                or file_path.suffix == ".pyc"
            ):
                continue

            archive_name = Path(project_root.name) / relative_path
            archive.write(file_path, archive_name.as_posix())

    response = HttpResponse(
        archive_buffer.getvalue(),
        content_type="application/zip",
    )
    response["Content-Disposition"] = (
        'attachment; filename="REFORCO_TIA_SILVANA.zip"'
    )
    return response
