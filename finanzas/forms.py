import zipfile
from datetime import date
from pathlib import PurePosixPath

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from .models import Categoria, DOCUMENT_RECEIPT_EXTENSIONS, IMAGE_RECEIPT_EXTENSIONS, Movimiento


class MovimientoForm(forms.ModelForm):
    class Meta:
        model = Movimiento
        fields = ["categoria", "monto", "descripcion", "fecha", "recibo"]
        labels = {
            "categoria": "Categoría",
            "monto": "Monto (Bs.)",
            "descripcion": "Descripción",
            "fecha": "Fecha",
            "recibo": "Adjuntar comprobante",
        }
        error_messages = {
            "categoria": {"required": "Debes seleccionar una categoría."},
            "monto": {"required": "Debes indicar un monto."},
            "fecha": {"required": "Debes indicar una fecha."},
        }
        widgets = {
            "fecha": forms.DateInput(attrs={"type": "date"}),
            "descripcion": forms.TextInput(attrs={"placeholder": "Ej. Compra semanal en el mercado"}),
            "recibo": forms.FileInput(
                attrs={"accept": "image/*,.pdf,.txt,.docx"}
            ),
        }

    def clean_recibo(self):
        archivo = self.cleaned_data.get("recibo")
        if not archivo or getattr(archivo, "_committed", False):
            return archivo

        extension = PurePosixPath(archivo.name).suffix.lower()
        if extension not in IMAGE_RECEIPT_EXTENSIONS | DOCUMENT_RECEIPT_EXTENSIONS:
            raise ValidationError("Adjunta una imagen, PDF, TXT o DOCX válido.")

        try:
            if extension in IMAGE_RECEIPT_EXTENSIONS:
                Image.open(archivo).verify()
            elif extension == ".pdf":
                if archivo.read(5) != b"%PDF-":
                    raise ValidationError("El archivo no parece ser un PDF válido.")
            elif extension == ".txt":
                muestra = archivo.read(4096)
                if b"\x00" in muestra:
                    raise ValidationError("El archivo TXT no contiene texto válido.")
            elif extension == ".docx":
                with zipfile.ZipFile(archivo) as docx:
                    contenido = set(docx.namelist())
                if "[Content_Types].xml" not in contenido or "word/document.xml" not in contenido:
                    raise ValidationError("El archivo no parece ser un DOCX válido.")
        except (
            UnidentifiedImageError,
            Image.DecompressionBombError,
            OSError,
            zipfile.BadZipFile,
        ) as error:
            raise ValidationError("El comprobante no coincide con el tipo de archivo indicado.") from error
        finally:
            archivo.seek(0)

        return archivo


class MovimientoFiltroForm(forms.Form):
    PERIODOS = (
        ("total", "Todo el tiempo"),
        ("anual", "Anual"),
        ("mensual", "Mensual"),
        ("semanal", "Semanal"),
    )
    MESES = [
        ("", "Selecciona un mes"),
        (1, "Enero"),
        (2, "Febrero"),
        (3, "Marzo"),
        (4, "Abril"),
        (5, "Mayo"),
        (6, "Junio"),
        (7, "Julio"),
        (8, "Agosto"),
        (9, "Septiembre"),
        (10, "Octubre"),
        (11, "Noviembre"),
        (12, "Diciembre"),
    ]

    categoria = forms.ModelChoiceField(
        queryset=Categoria.objects.none(),
        required=False,
        widget=forms.HiddenInput,
    )
    periodo = forms.ChoiceField(choices=PERIODOS, label="Periodo", required=False)
    anio = forms.IntegerField(
        label="Año",
        required=False,
        min_value=1,
        max_value=9999,
        widget=forms.NumberInput(attrs={"min": 1, "max": 9999}),
    )
    mes = forms.TypedChoiceField(
        choices=MESES,
        label="Mes",
        required=False,
        coerce=int,
        empty_value=None,
    )
    semana = forms.IntegerField(
        label="Semana ISO",
        required=False,
        min_value=1,
        max_value=53,
        widget=forms.NumberInput(attrs={"min": 1, "max": 53}),
    )

    def __init__(self, *args, tipo_movimiento, **kwargs):
        hoy = timezone.localdate()
        initial = {
            "periodo": "total",
            "anio": hoy.year,
            "mes": hoy.month,
            "semana": hoy.isocalendar().week,
        }
        initial.update(kwargs.pop("initial", {}))
        kwargs["initial"] = initial
        super().__init__(*args, **kwargs)
        self.fields["categoria"].queryset = Categoria.objects.filter(tipo=tipo_movimiento)

    def clean(self):
        cleaned_data = super().clean()
        periodo = cleaned_data.get("periodo") or "total"
        cleaned_data["periodo"] = periodo

        if periodo in {"anual", "mensual", "semanal"} and not cleaned_data.get("anio"):
            self.add_error("anio", "Selecciona un año para aplicar este periodo.")
        if periodo == "mensual" and not cleaned_data.get("mes"):
            self.add_error("mes", "Selecciona un mes para aplicar el filtro mensual.")
        if periodo == "semanal" and not cleaned_data.get("semana"):
            self.add_error("semana", "Indica una semana ISO entre 1 y 53.")
        if periodo == "semanal" and cleaned_data.get("anio") and cleaned_data.get("semana"):
            try:
                date.fromisocalendar(cleaned_data["anio"], cleaned_data["semana"], 1)
            except (OverflowError, ValueError):
                self.add_error(
                    "semana",
                    f"El año {cleaned_data['anio']} no tiene esa semana ISO.",
                )

        return cleaned_data
