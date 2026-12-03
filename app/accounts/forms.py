
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password

from .models import Profile

User = get_user_model()


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Student ID Number",
        widget=forms.TextInput(attrs={
            "placeholder": "e.g. 024A-XXXX",
            "autocomplete": "username",
            "readonly": "readonly",
        }),
    )

    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            "placeholder": "Enter password",
            "autocomplete": "current-password",
            "readonly": "readonly",
        }),
    )

class RegisterForm(forms.Form):
    id_number = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={
            "placeholder": "e.g. 024A-XXXX",
            "autocomplete": "off",
        })
    )

    first_name = forms.CharField(
        max_length=60,
        widget=forms.TextInput(attrs={
            "placeholder": "First name",
            "autocomplete": "off",
        })
    )

    last_name = forms.CharField(
        max_length=60,
        widget=forms.TextInput(attrs={
            "placeholder": "Last Name",
            "autocomplete": "off",
        })
    )

    middle_initial = forms.CharField(
        max_length=2,
        required=False,
        widget=forms.TextInput(attrs={
            "placeholder": "M.I",
            "autocomplete": "off",
        })
    )

    password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "placeholder": "Enter password",
            "autocomplete": "new-password",
        })
    )

    password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "placeholder": "Confirm Password",
            "autocomplete": "new-password",
        })
    )

    def clean_id_number(self):
        id_number = self.cleaned_data["id_number"].strip()

        if User.objects.filter(username__iexact=id_number).exists():
            raise forms.ValidationError(
                "This ID number is already registered."
            )

        return id_number

    def clean(self):
        data = super().clean()

        p1 = data.get("password1")
        p2 = data.get("password2")

        if p1 and p2:
            if p1 != p2:
                self.add_error("password2", "Passwords do not match.")
            else:
                try:
                    validate_password(p1)
                except forms.ValidationError as e:
                    self.add_error("password1", e)

        return data

    def save(self):
        d = self.cleaned_data

        user = User.objects.create_user(
            username=d["id_number"],
            password=d["password1"],
            first_name=d["first_name"],
            last_name=d["last_name"],
            is_staff=False,
            is_superuser=False,
        )

        Profile.objects.create(
            user=user,
            role="student",
            middle_initial=d["middle_initial"]
        )

        return user


class ForgotPasswordForm(forms.Form):
    id_number = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={
            "placeholder": "e.g. 024A-XXXX"
        })
    )

    first_name = forms.CharField(
        max_length=60,
        widget=forms.TextInput(attrs={
            "placeholder": "First name"
        })
    )

    last_name = forms.CharField(
        max_length=60,
        widget=forms.TextInput(attrs={
            "placeholder": "Last Name"
        })
    )

    def clean(self):
        data = super().clean()

        id_number = data.get("id_number")
        first = data.get("first_name")
        last = data.get("last_name")

        if id_number and first and last:
            user = User.objects.filter(
                username__iexact=id_number.strip(),
                first_name__iexact=first.strip(),
                last_name__iexact=last.strip(),
                is_active=True,
                is_staff=False,
            ).first()

            if not user:
                raise forms.ValidationError(
                    "We couldn't find a student account matching those details."
                )

            self.user = user

        return data


class ResetPasswordForm(forms.Form):
    password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "placeholder": "Enter new password"
        })
    )

    password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "placeholder": "Confirm new password"
        })
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean(self):
        data = super().clean()

        p1 = data.get("password1")
        p2 = data.get("password2")

        if p1 and p2:
            if p1 != p2:
                self.add_error("password2", "Passwords do not match.")
            else:
                try:
                    validate_password(p1, self.user)
                except forms.ValidationError as e:
                    self.add_error("password1", e)

        return data



class EditUserForm(forms.Form):
    first_name = forms.CharField(max_length=60)
    last_name = forms.CharField(max_length=60)
    email = forms.EmailField(required=False)
    middle_initial = forms.CharField(max_length=2, required=False)

    role = forms.ChoiceField(
        choices=Profile.ROLE_CHOICES
    )

    is_active = forms.BooleanField(required=False)

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

        if user:
            profile, created = Profile.objects.get_or_create(
                user=user,
                defaults={
                    "role": "admin" if user.is_staff else "student"
                }
            )

            if not self.is_bound:
                self.initial.update({
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "email": user.email,
                    "middle_initial": profile.middle_initial,
                    "role": profile.role,
                    "is_active": user.is_active,
                })

    def save(self):
        user = self.user
        data = self.cleaned_data

        user.first_name = data["first_name"]
        user.last_name = data["last_name"]
        user.email = data["email"]
        user.is_active = data["is_active"]

        user.is_staff = data["role"] == "admin"

        # Do not accidentally remove superuser privileges.
        user.save()

        profile, created = Profile.objects.get_or_create(user=user)
        profile.role = data["role"]
        profile.middle_initial = data["middle_initial"]
        profile.save()

        return user
