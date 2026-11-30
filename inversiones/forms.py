from django import forms

from .models import GastoOperativo, Inversion, Venta


class InversionForm(forms.ModelForm):
    class Meta:
        model = Inversion
        fields = ["nombre", "descripcion", "capital_invertido", "fecha_compra"]
        labels = {
            "nombre": "Nombre del lote",
            "descripcion": "Descripción",
            "capital_invertido": "Capital invertido (Bs.)",
            "fecha_compra": "Fecha de compra",
        }
        widgets = {
            "fecha_compra": forms.DateInput(attrs={"type": "date"}),
            "descripcion": forms.Textarea(attrs={"rows": 2}),
        }


class GastoOperativoForm(forms.ModelForm):
    class Meta:
        model = GastoOperativo
        fields = ["concepto", "monto", "fecha", "comprobante"]
        labels = {"concepto": "Concepto", "monto": "Monto (Bs.)", "fecha": "Fecha"}
        widgets = {
            "fecha": forms.DateInput(attrs={"type": "date"}),
            "comprobante": forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"}),
        }


class VentaForm(forms.ModelForm):
    class Meta:
        model = Venta
        fields = ["cliente", "monto", "cantidad", "fecha", "comprobante"]
        labels = {"cliente": "Cliente (opcional)", "monto": "Monto (Bs.)", "cantidad": "Cantidad", "fecha": "Fecha"}
        widgets = {
            "fecha": forms.DateInput(attrs={"type": "date"}),
            "comprobante": forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"}),
        }
