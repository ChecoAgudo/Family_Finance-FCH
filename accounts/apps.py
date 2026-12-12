from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Cuentas y Roles"

    def ready(self):
        # Personalización del panel de administración (Fase 2).
        from django.contrib import admin

        from . import signals

        admin.site.site_header = "Administración · Finanzas Familiares"
        admin.site.site_title = "Finanzas Familiares"
        admin.site.index_title = "Panel de control del administrador"
