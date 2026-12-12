from decimal import Decimal

from django.db import models
from django.db.models import Avg

from accounts.models import EspacioFinanciero
from family_finance.image_utils import comprimir_si_es_nuevo


class TipoServicio(models.TextChoices):
    LUZ = "LUZ", "Luz"
    AGUA = "AGUA", "Agua"
    GAS = "GAS", "Gas"
    INTERNET = "INTERNET", "Internet"
    MERCADO = "MERCADO", "Mercado / Alimentación"


class RegistroServicio(models.Model):
    """
    Gasto mensual de un servicio básico del hogar.
    Un (tipo, mes, año) es único: un solo registro por servicio y periodo.
    """

    tipo = models.CharField(max_length=10, choices=TipoServicio.choices)
    espacio = models.ForeignKey(
        EspacioFinanciero,
        on_delete=models.PROTECT,
        related_name="registros_servicio",
    )
    monto = models.DecimalField(max_digits=10, decimal_places=2)
    mes = models.PositiveSmallIntegerField(help_text="1-12")
    anio = models.PositiveSmallIntegerField()
    consumo_unidades = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True,
        help_text="Ej. kWh para Luz, m³ para Agua/Gas. Opcional.",
    )
    integrantes_hogar = models.PositiveSmallIntegerField(
        default=1, help_text="Número de integrantes para el cálculo de gasto per cápita.",
    )
    comprobante = models.ImageField(upload_to="servicios/%Y/%m/", null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-anio", "-mes"]
        verbose_name = "Registro de Servicio"
        verbose_name_plural = "Registros de Servicios"
        constraints = [
            models.UniqueConstraint(
                fields=["espacio", "tipo", "mes", "anio"],
                name="unico_servicio_por_espacio_mes_anio",
            )
        ]

    def save(self, *args, **kwargs):
        comprimir_si_es_nuevo(self, "comprobante")
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.get_tipo_display()} {self.mes:02d}/{self.anio}: {self.monto}"

    # ---------------------------------------------------------------
    # Motor de estadísticas y promedios
    # ---------------------------------------------------------------
    @classmethod
    def promedio_mensual(
        cls,
        tipo: str,
        espacio: EspacioFinanciero,
        meses: int = 3,
        excluir_id: int | None = None,
    ) -> Decimal:
        """
        Promedio de gasto de un servicio en los últimos `meses` periodos
        (uso típico: 3, 6 o 12 meses), excluyendo opcionalmente el registro actual.
        """
        qs = cls.objects.filter(tipo=tipo, espacio=espacio).order_by("-anio", "-mes")
        if excluir_id:
            qs = qs.exclude(pk=excluir_id)
        qs = qs[:meses]
        return qs.aggregate(prom=Avg("monto"))["prom"] or Decimal("0.00")

    @property
    def gasto_per_capita(self) -> Decimal:
        if not self.integrantes_hogar:
            return self.monto
        return round(self.monto / self.integrantes_hogar, 2)

    @property
    def variacion_vs_promedio_3m(self) -> Decimal | None:
        """% de variación de este registro contra el promedio de los 3 periodos anteriores."""
        promedio = RegistroServicio.promedio_mensual(
            self.tipo,
            self.espacio,
            meses=3,
            excluir_id=self.pk,
        )
        if not promedio:
            return None
        return round(((self.monto - promedio) / promedio) * 100, 2)

    @property
    def alerta_subida(self) -> bool:
        """True si el gasto actual subió más de 10% respecto al promedio histórico de 3 meses."""
        variacion = self.variacion_vs_promedio_3m
        return variacion is not None and variacion > 10
