from django import forms

from .models import Movimiento


class MovimientoForm(forms.ModelForm):
    class Meta:
        model = Movimiento
        fields = ["categoria", "monto", "descripcion", "fecha", "recibo"]
        labels = {
            "categoria": "Categoría",
            "monto": "Monto (Bs.)",
            "descripcion": "Descripción",
            "fecha": "Fecha",
            "recibo": "Foto del recibo",
        }
        error_messages = {
            "categoria": {"required": "Debes seleccionar una categoría."},
            "monto": {"required": "Debes indicar un monto."},
            "fecha": {"required": "Debes indicar una fecha."},
        }
        widgets = {
            "fecha": forms.DateInput(attrs={"type": "date"}),
            "descripcion": forms.TextInput(attrs={"placeholder": "Ej. Compra semanal en el mercado"}),
            # accept + capture abren directamente la cámara del celular.
            "recibo": forms.FileInput(attrs={"accept": "image/*", "capture": "environment"}),
        }
