from django.contrib import admin

from accounts.admin_helpers import EspacioAdminMixin
from .models import GastoOperativo, Inversion, Venta


class GastoOperativoInline(admin.TabularInline):
    model = GastoOperativo
    extra = 1


class VentaInline(admin.TabularInline):
    model = Venta
    extra = 1


@admin.register(Inversion)
class InversionAdmin(EspacioAdminMixin, admin.ModelAdmin):
    list_display = (
        "nombre", "capital_invertido", "gastos_operativos_total",
        "ingresos_ventas_total", "ganancia_neta", "roi_pct", "activa",
    )
    list_filter = ("activa",)
    inlines = [GastoOperativoInline, VentaInline]
