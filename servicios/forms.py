from django import forms

from .models import RegistroServicio


class RegistroServicioForm(forms.ModelForm):
    class Meta:
        model = RegistroServicio
        fields = ["tipo", "monto", "mes", "anio", "consumo_unidades", "integrantes_hogar", "comprobante"]
        labels = {
            "tipo": "Servicio",
            "monto": "Monto (Bs.)",
            "mes": "Mes (1-12)",
            "anio": "Año",
            "consumo_unidades": "Consumo (kWh / m³, opcional)",
            "integrantes_hogar": "Integrantes del hogar",
            "comprobante": "Foto de la factura",
        }
        widgets = {
            "comprobante": forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"}),
        }
