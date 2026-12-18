from educators.models import TeacherProfile
from user_accounts.access import is_school_admin
from user_accounts.models import User


def active_teacher_profile_for(user):
    if not user.is_authenticated or not user.is_active:
        return None
    if user.role not in (User.Role.TEACHER, User.Role.ADMIN) and not is_school_admin(user):
        return None
    return TeacherProfile.objects.filter(
        user=user,
        status=TeacherProfile.Status.ACTIVE,
    ).first()
