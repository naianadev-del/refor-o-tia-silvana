from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError

from user_accounts.models import User


class AdminUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
            "email",
            "first_name",
            "last_name",
            "photo",
            "role",
            "is_staff",
            "is_active",
            "is_superuser",
        )

    def clean_email(self):
        email = User.objects.normalize_email(
            self.cleaned_data["email"].strip()
        )
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Já existe uma conta com este e-mail.")
        return email
