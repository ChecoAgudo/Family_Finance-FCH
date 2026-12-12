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
