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
    path("", views.home, name="dashboard"),
    path("solo-admin/", views.solo_admin_demo, name="solo_admin_demo"),
    # Las rutas de finanzas, servicios e inversiones se agregan en la Fase 3.
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
