import zipfile
from pathlib import PurePosixPath

from django import forms
from django.core.exceptions import ValidationError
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
        ("semanal", "Semanal"),
        ("mensual", "Mensual"),
        ("anual", "Anual"),
        ("personalizado", "Rango personalizado"),
    )

    categoria = forms.ModelChoiceField(
        queryset=Categoria.objects.none(),
        required=False,
        widget=forms.HiddenInput,
    )
    periodo = forms.ChoiceField(
        choices=PERIODOS,
        required=False,
        widget=forms.HiddenInput,
    )
    desde = forms.DateField(
        label="Desde",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    hasta = forms.DateField(
        label="Hasta",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    def __init__(self, *args, tipo_movimiento, **kwargs):
        if args and args[0] is not None:
            data = args[0].copy()
            if data.get("periodo", "total") != "personalizado":
                data.pop("desde", None)
                data.pop("hasta", None)
            args = (data, *args[1:])
        super().__init__(*args, **kwargs)
        self.fields["categoria"].queryset = Categoria.objects.filter(tipo=tipo_movimiento)

    def clean(self):
        cleaned_data = super().clean()
        periodo = cleaned_data.get("periodo") or "total"
        cleaned_data["periodo"] = periodo

        if periodo == "personalizado":
            desde = cleaned_data.get("desde")
            hasta = cleaned_data.get("hasta")
            if not desde:
                self.add_error("desde", "Indica la fecha de inicio.")
            if not hasta:
                self.add_error("hasta", "Indica la fecha de fin.")
            if desde and hasta and desde > hasta:
                self.add_error("hasta", "La fecha de fin debe ser posterior al inicio.")

        return cleaned_data
