from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from . import views

urlpatterns = [
    path("admin/", admin.site.urls),
    # django.contrib.auth.urls ya trae, bajo el prefijo accounts/:
    # login/, logout/, password_change/, password_reset/, etc.
    # Usa la plantilla registration/login.html que creamos en esta fase.
    path("accounts/", include("django.contrib.auth.urls")),
    path("oauth/", include("allauth.urls")),
    path("cuentas/", include("accounts.urls")),
    path("", views.dashboard, name="dashboard"),
    path("dashboard/evolucion-categoria/", views.dashboard_evolucion, name="dashboard_evolucion"),
    path("familia/", views.family_admin, name="family_admin"),
    path("solo-admin/", views.solo_admin_demo, name="solo_admin_demo"),
    path("finanzas/", include("finanzas.urls")),
    path("gastos/", include("servicios.urls")),
    path("inversiones/", include("inversiones.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
