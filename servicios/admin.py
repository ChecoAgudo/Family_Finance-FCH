from django.contrib import admin

from .models import RegistroServicio


@admin.register(RegistroServicio)
class RegistroServicioAdmin(admin.ModelAdmin):
    list_display = ("tipo", "mes", "anio", "monto", "gasto_per_capita", "alerta_subida")
    list_filter = ("tipo", "anio")
    ordering = ("-anio", "-mes")
