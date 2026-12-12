from django.contrib import admin

from accounts.admin_helpers import EspacioAdminMixin
from .models import RegistroServicio


@admin.register(RegistroServicio)
class RegistroServicioAdmin(EspacioAdminMixin, admin.ModelAdmin):
    list_display = ("tipo", "mes", "anio", "monto", "gasto_per_capita", "alerta_subida")
    list_filter = ("tipo", "anio")
    ordering = ("-anio", "-mes")
