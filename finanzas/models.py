from decimal import Decimal
from pathlib import PurePosixPath

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from accounts.models import EspacioFinanciero
from family_finance.image_utils import comprimir_si_es_nuevo

IMAGE_RECEIPT_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff",
}
DOCUMENT_RECEIPT_EXTENSIONS = {".pdf", ".txt", ".docx"}


class Categoria(models.Model):
    """Categoría de ingreso o egreso (Sueldo, Mercado, Luz, Otros, etc.)."""

    class Tipo(models.TextChoices):
        INGRESO = "INGRESO", "Ingreso"
        EGRESO = "EGRESO", "Egreso"

    nombre = models.CharField(max_length=60, unique=True)
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    icono = models.CharField(
        max_length=40, blank=True,
        help_text="Nombre de ícono para el frontend (ej. 'shopping-cart').",
    )
    color = models.CharField(max_length=7, default="#4F46E5", help_text="Color HEX usado en los gráficos Chart.js")
    activa = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Categorías"
        ordering = ["tipo", "nombre"]

    def __str__(self) -> str:
        return f"{self.nombre} ({self.get_tipo_display()})"


class Movimiento(models.Model):
    """
    Ingreso o egreso registrado por un miembro de la familia.
    El tipo y la semana/año ISO se derivan automáticamente de la categoría y la fecha.
    """

    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="movimientos")
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="movimientos"
    )
    espacio = models.ForeignKey(
        EspacioFinanciero,
        on_delete=models.PROTECT,
        related_name="movimientos",
    )
    tipo = models.CharField(max_length=10, choices=Categoria.Tipo.choices, editable=False)
    monto = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    descripcion = models.CharField(max_length=255, blank=True)
    fecha = models.DateField(default=timezone.localdate)
    semana_iso = models.PositiveSmallIntegerField(editable=False)
    anio = models.PositiveSmallIntegerField(editable=False)
    recibo = models.FileField(
        upload_to="recibos/%Y/%m/", null=True, blank=True,
        help_text="Imagen, PDF, TXT o DOCX del comprobante.",
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-creado_en"]
        indexes = [models.Index(fields=["anio", "semana_iso"])]
        verbose_name = "Movimiento"
        verbose_name_plural = "Movimientos"

    def save(self, *args, **kwargs):
        anio_iso, semana_iso, _ = self.fecha.isocalendar()
        self.anio = anio_iso
        self.semana_iso = semana_iso
        self.tipo = self.categoria.tipo
        if self.recibo and PurePosixPath(self.recibo.name).suffix.lower() in IMAGE_RECEIPT_EXTENSIONS:
            comprimir_si_es_nuevo(self, "recibo")
        super().save(*args, **kwargs)

    @property
    def recibo_es_imagen(self) -> bool:
        if not self.recibo:
            return False
        extension = PurePosixPath(self.recibo.name).suffix.lower()
        return not extension or extension not in DOCUMENT_RECEIPT_EXTENSIONS

    def __str__(self) -> str:
        signo = "+" if self.tipo == Categoria.Tipo.INGRESO else "-"
        return f"{signo}{self.monto} · {self.categoria.nombre} ({self.fecha:%d/%m/%Y})"

    # ---------------------------------------------------------------
    # Propiedades y métodos de clase para el Dashboard (Fase 5)
    # ---------------------------------------------------------------
    @classmethod
    def saldo_familiar(cls, espacio: EspacioFinanciero) -> Decimal:
        """Saldo disponible = ingresos menos egresos del espacio financiero."""
        qs = cls.objects.filter(espacio=espacio)
        ingresos = qs.filter(tipo=Categoria.Tipo.INGRESO).aggregate(t=Sum("monto"))["t"] or Decimal("0.00")
        egresos = qs.filter(tipo=Categoria.Tipo.EGRESO).aggregate(t=Sum("monto"))["t"] or Decimal("0.00")
        return ingresos - egresos

    @classmethod
    def balance_semana(cls, anio: int, semana_iso: int, espacio: EspacioFinanciero) -> Decimal:
        """Balance de una semana ISO específica dentro del espacio."""
        qs = cls.objects.filter(espacio=espacio, anio=anio, semana_iso=semana_iso)
        ingresos = qs.filter(tipo=Categoria.Tipo.INGRESO).aggregate(t=Sum("monto"))["t"] or Decimal("0.00")
        egresos = qs.filter(tipo=Categoria.Tipo.EGRESO).aggregate(t=Sum("monto"))["t"] or Decimal("0.00")
        return ingresos - egresos

    @classmethod
    def total_por_tipo(
        cls,
        tipo: str,
        espacio: EspacioFinanciero,
        anio: int = None,
        mes: int = None,
    ) -> Decimal:
        """Total de ingresos o egresos del espacio, opcionalmente por año/mes."""
        qs = cls.objects.filter(espacio=espacio, tipo=tipo)
        if anio:
            qs = qs.filter(fecha__year=anio)
        if mes:
            qs = qs.filter(fecha__month=mes)
        return qs.aggregate(t=Sum("monto"))["t"] or Decimal("0.00")


class ActividadMovimiento(models.Model):
    class Accion(models.TextChoices):
        EDITADO = "EDITADO", "Editado"
        ELIMINADO = "ELIMINADO", "Eliminado"

    espacio = models.ForeignKey(
        EspacioFinanciero,
        on_delete=models.CASCADE,
        related_name="actividad_movimientos",
    )
    accion = models.CharField(max_length=10, choices=Accion.choices)
    actor = models.CharField(max_length=150)
    detalle = models.CharField(max_length=255)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
        verbose_name = "Actividad de movimiento"
        verbose_name_plural = "Actividad de movimientos"

    def __str__(self) -> str:
        return f"{self.get_accion_display()} · {self.actor} · {self.detalle}"
