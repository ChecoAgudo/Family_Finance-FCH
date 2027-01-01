from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Sum

from .models import GastoOperativo, Inversion, Venta


class InversionForm(forms.ModelForm):
    capital_invertido = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=12,
        decimal_places=2,
        label="Capital invertido (Bs.)",
        help_text="Monto total pagado para adquirir todos los productos del lote.",
        widget=forms.NumberInput(attrs={"min": "0.01", "step": "0.01", "placeholder": "Ej. 1700.00"}),
    )
    cantidad_adquirida = forms.IntegerField(
        min_value=1,
        label="Unidades compradas",
        help_text="Cantidad total de productos que incluye este lote.",
        widget=forms.NumberInput(attrs={"min": "1", "step": "1", "placeholder": "Ej. 80"}),
    )

    class Meta:
        model = Inversion
        fields = ["nombre", "descripcion", "capital_invertido", "cantidad_adquirida", "fecha_compra"]
        labels = {
            "nombre": "Nombre del lote",
            "descripcion": "Descripción del producto o lote",
            "fecha_compra": "Fecha de compra",
        }
        help_texts = {
            "nombre": "Identifica el producto o lote, por ejemplo: Lote de paraguas.",
            "descripcion": "Agrega detalles útiles como el producto, proveedor o condiciones de compra.",
            "fecha_compra": "Día en que compraste el lote.",
        }
        widgets = {
            "fecha_compra": forms.DateInput(attrs={"type": "date"}),
            "descripcion": forms.Textarea(attrs={"rows": 2, "placeholder": "Ej. Paraguas plegables, compra al por mayor"}),
        }

    def clean_cantidad_adquirida(self):
        cantidad = self.cleaned_data["cantidad_adquirida"]
        if self.instance.pk:
            vendidas = self.instance.ventas.aggregate(total=Sum("cantidad"))["total"] or 0
            if cantidad < vendidas:
                raise ValidationError(
                    f"No puedes registrar menos de las {vendidas} unidades que ya se vendieron."
                )
        return cantidad


class GastoOperativoForm(forms.ModelForm):
    monto = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=10,
        decimal_places=2,
        label="Monto total (Bs.)",
        help_text="Importe total pagado por este gasto operativo.",
        widget=forms.NumberInput(attrs={"min": "0.01", "step": "0.01", "placeholder": "Ej. 25.00"}),
    )

    class Meta:
        model = GastoOperativo
        fields = ["concepto", "monto", "fecha", "comprobante"]
        labels = {
            "concepto": "Concepto del gasto",
            "fecha": "Fecha del gasto",
            "comprobante": "Comprobante (opcional)",
        }
        help_texts = {
            "concepto": "Describe el gasto asociado al lote, por ejemplo: envío, empaque o comisión.",
            "fecha": "Día en que se realizó el gasto.",
            "comprobante": "Adjunta una imagen del recibo o comprobante si lo tienes.",
        }
        widgets = {
            "concepto": forms.TextInput(attrs={"placeholder": "Ej. Envío del lote"}),
            "fecha": forms.DateInput(attrs={"type": "date"}),
            "comprobante": forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"}),
        }


class VentaForm(forms.ModelForm):
    precio_unitario = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=10,
        decimal_places=2,
        label="Precio por unidad (Bs.)",
        help_text="Precio cobrado por cada producto. El total se calcula automáticamente.",
        widget=forms.NumberInput(attrs={"min": "0.01", "step": "0.01", "placeholder": "Ej. 25.00"}),
    )

    def __init__(self, *args, inversion=None, **kwargs):
        self.inversion = inversion
        super().__init__(*args, **kwargs)

    class Meta:
        model = Venta
        fields = ["vendedor", "cliente", "precio_unitario", "cantidad", "fecha", "comprobante"]
        labels = {
            "vendedor": "Persona que realizó la venta o entrega",
            "cliente": "Cliente (opcional)",
            "cantidad": "Unidades vendidas",
            "fecha": "Fecha de la venta",
            "comprobante": "Comprobante (opcional)",
        }
        help_texts = {
            "vendedor": "Nombre de quien realizó esta venta o entrega; puede cambiar en cada registro.",
            "cliente": "Nombre de quien compró el producto, si deseas llevar ese dato.",
            "cantidad": "Número de unidades vendidas en esta operación.",
            "fecha": "Día en que se realizó la venta.",
            "comprobante": "Adjunta una imagen del comprobante si lo tienes.",
        }
        widgets = {
            "vendedor": forms.TextInput(attrs={"placeholder": "Ej. Ana Pérez"}),
            "cliente": forms.TextInput(attrs={"placeholder": "Ej. Cliente o comprador"}),
            "cantidad": forms.NumberInput(attrs={"min": "1", "step": "1", "placeholder": "Ej. 2"}),
            "fecha": forms.DateInput(attrs={"type": "date"}),
            "comprobante": forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        cantidad = cleaned_data.get("cantidad")
        if self.inversion and cantidad and self.inversion.unidades_disponibles is not None:
            disponibles = self.inversion.unidades_disponibles
            if cantidad > disponibles:
                self.add_error(
                    "cantidad",
                    f"Solo quedan {disponibles} unidades disponibles en este lote.",
                )
        return cleaned_data

    def save(self, commit=True):
        venta = super().save(commit=False)
        venta.monto = venta.precio_unitario * venta.cantidad
        if commit:
            venta.save()
            self.save_m2m()
        return venta
