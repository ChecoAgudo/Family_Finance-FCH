from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import EspacioFinanciero, Usuario


class RegistroUsuarioForm(UserCreationForm):
    email = forms.EmailField(required=True, label="Correo electrónico")

    class Meta(UserCreationForm.Meta):
        model = Usuario
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "telefono",
        )
        labels = {
            "username": "Nombre de usuario",
            "first_name": "Nombre",
            "last_name": "Apellido",
            "telefono": "Teléfono (opcional)",
        }

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta con ese correo electrónico.")
        return email


class PerfilUsuarioForm(forms.ModelForm):
    class Meta:
        model = Usuario
        fields = ("first_name", "last_name", "telefono", "fecha_nacimiento", "avatar")
        labels = {
            "first_name": "Nombre",
            "last_name": "Apellido",
            "telefono": "Teléfono",
            "fecha_nacimiento": "Fecha de nacimiento",
            "avatar": "Foto de perfil",
        }
        help_texts = {
            "avatar": "Si no cargas una foto, se mostrará la de Google cuando esté disponible.",
        }
        widgets = {
            "fecha_nacimiento": forms.DateInput(attrs={"type": "date"}),
            "avatar": forms.ClearableFileInput(attrs={"accept": "image/*"}),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if avatar and avatar.size > 5 * 1024 * 1024:
            raise forms.ValidationError("La foto debe pesar menos de 5 MB.")
        return avatar


class EspacioGrupoForm(forms.ModelForm):
    class Meta:
        model = EspacioFinanciero
        fields = ["nombre"]
        labels = {"nombre": "Nombre del grupo"}
        widgets = {"nombre": forms.TextInput(attrs={"placeholder": "Ej. Finanzas del hogar"})}


class CodigoInvitacionForm(forms.Form):
    codigo = forms.CharField(
        max_length=64,
        label="Código de invitación",
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
