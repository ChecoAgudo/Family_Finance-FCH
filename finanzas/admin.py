from django.contrib import admin

from accounts.admin_helpers import EspacioAdminMixin
from .models import Categoria, Movimiento


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "tipo", "color", "activa")
    list_filter = ("tipo", "activa")
    search_fields = ("nombre",)


@admin.register(Movimiento)
class MovimientoAdmin(EspacioAdminMixin, admin.ModelAdmin):
    list_display = ("fecha", "tipo", "categoria", "usuario", "monto", "anio", "semana_iso")
    list_filter = ("tipo", "categoria", "anio")
    search_fields = ("descripcion", "usuario__username")
    date_hierarchy = "fecha"
    readonly_fields = ("tipo", "anio", "semana_iso")
