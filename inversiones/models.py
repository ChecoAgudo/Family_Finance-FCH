from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum

from accounts.models import EspacioFinanciero
from family_finance.image_utils import comprimir_si_es_nuevo


class Inversion(models.Model):
    """
    Lote de mercadería comprada para reventa online.
    Agrupa el capital invertido, los gastos operativos y las ventas de ese lote.
    """

    nombre = models.CharField(max_length=120, help_text="Ej. 'Lote de ropa - Noviembre 2026'")
    descripcion = models.TextField(blank=True)
    capital_invertido = models.DecimalField(max_digits=12, decimal_places=2)
    cantidad_adquirida = models.PositiveIntegerField(null=True, blank=True)
    fecha_compra = models.DateField()
    responsable = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="inversiones"
    )
    espacio = models.ForeignKey(
        EspacioFinanciero,
        on_delete=models.PROTECT,
        related_name="inversiones",
    )
    activa = models.BooleanField(default=True, help_text="False cuando el lote se cierra/liquida.")
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha_compra"]
        verbose_name = "Inversión"
        verbose_name_plural = "Inversiones"

    def __str__(self) -> str:
        return f"{self.nombre} (Capital: {self.capital_invertido})"

    # ---------------------------------------------------------------
    # Propiedades calculadas: ganancia neta, margen y ROI
    # ---------------------------------------------------------------
    @property
    def gastos_operativos_total(self) -> Decimal:
        return self.gastos.aggregate(t=Sum("monto"))["t"] or Decimal("0.00")

    @property
    def ingresos_ventas_total(self) -> Decimal:
        return self.ventas.aggregate(t=Sum("monto"))["t"] or Decimal("0.00")

    @property
    def unidades_vendidas(self) -> int:
        return self.ventas.aggregate(t=Sum("cantidad"))["t"] or 0

    @property
    def unidades_disponibles(self) -> int | None:
        if self.cantidad_adquirida is None:
            return None
        return max(self.cantidad_adquirida - self.unidades_vendidas, 0)

    @property
    def ganancia_neta(self) -> Decimal:
        """G_n = I_v - C_i - G_o"""
        return self.ingresos_ventas_total - self.capital_invertido - self.gastos_operativos_total

    @property
    def margen_ganancia_pct(self) -> Decimal:
        """Margen = Ganancia Neta / Ingresos por Ventas * 100"""
        ingresos = self.ingresos_ventas_total
        if not ingresos:
            return Decimal("0.00")
        return round((self.ganancia_neta / ingresos) * 100, 2)

    @property
    def roi_pct(self) -> Decimal:
        """ROI = Ganancia Neta / (Capital Invertido + Gastos Operativos) * 100"""
        costo_total = self.capital_invertido + self.gastos_operativos_total
        if not costo_total:
            return Decimal("0.00")
        return round((self.ganancia_neta / costo_total) * 100, 2)

    @property
    def capital_reinversion(self) -> Decimal:
        """Monto que debe reservarse para reponer mercadería (el capital original)."""
        return self.capital_invertido

    @property
    def ganancia_libre(self) -> Decimal:
        """Ganancia neta disponible para el presupuesto familiar (nunca negativa)."""
        return max(self.ganancia_neta, Decimal("0.00"))


class GastoOperativo(models.Model):
    """Gasto asociado a un lote: envíos, empaques, comisiones, publicidad, etc."""

    inversion = models.ForeignKey(Inversion, on_delete=models.CASCADE, related_name="gastos")
    concepto = models.CharField(max_length=120)
    monto = models.DecimalField(max_digits=10, decimal_places=2)
    fecha = models.DateField()
    comprobante = models.ImageField(upload_to="inversiones/gastos/%Y/%m/", null=True, blank=True)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "Gasto Operativo"
        verbose_name_plural = "Gastos Operativos"

    def save(self, *args, **kwargs):
        comprimir_si_es_nuevo(self, "comprobante")
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.concepto}: {self.monto}"


class Venta(models.Model):
    """Venta individual realizada dentro de un lote de inversión."""

    inversion = models.ForeignKey(Inversion, on_delete=models.CASCADE, related_name="ventas")
    vendedor = models.CharField(max_length=120, blank=True)
    cliente = models.CharField(max_length=120, blank=True)
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    monto = models.DecimalField(max_digits=10, decimal_places=2)
    cantidad = models.PositiveIntegerField(default=1)
    fecha = models.DateField()
    comprobante = models.ImageField(upload_to="inversiones/ventas/%Y/%m/", null=True, blank=True)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "Venta"
        verbose_name_plural = "Ventas"

    def save(self, *args, **kwargs):
        comprimir_si_es_nuevo(self, "comprobante")
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"Venta {self.cliente or 's/n'}: {self.monto} (x{self.cantidad})"
