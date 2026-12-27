from urllib.parse import urlsplit

from django.conf import settings

from finanzas.models import ActividadMovimiento

from .models import NotificacionSistema
from .space_utils import (
    etiqueta_rol_espacio,
    espacio_actual,
    espacios_de_usuario,
    puede_editar_espacio,
)


def _foto_perfil_url(usuario):
    if usuario.avatar:
        return usuario.avatar.url

    extra_data = usuario.socialaccount_set.filter(provider="google").values_list(
        "extra_data", flat=True
    ).first()
    foto_google = extra_data.get("picture") if extra_data else None
    if not isinstance(foto_google, str):
        return None

    try:
        foto_parseada = urlsplit(foto_google)
    except ValueError:
        return None
    host = foto_parseada.hostname or ""
    if (
        foto_parseada.scheme == "https"
        and (host == "googleusercontent.com" or host.endswith(".googleusercontent.com"))
    ):
        return foto_google
    return None


def espacios_financieros(request):
    email_smtp_configured = (
        settings.EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend"
        and bool(settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD)
    )
    if not request.user.is_authenticated:
        return {
            "google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED,
            "email_smtp_configured": email_smtp_configured,
            "foto_perfil_url": None,
        }
    espacio = espacio_actual(request)
    return {
        "espacios_financieros": espacios_de_usuario(request.user),
        "espacio_actual": espacio,
        "rol_espacio_actual": etiqueta_rol_espacio(request, espacio),
        "puede_editar_espacio": puede_editar_espacio(request),
        "notificaciones_sistema": NotificacionSistema.objects.filter(usuario=request.user)
        .select_related("espacio")[:8],
        "notificaciones_no_leidas": NotificacionSistema.objects.filter(
            usuario=request.user,
            leida_en__isnull=True,
        ).count(),
        "actividad_reciente_global": ActividadMovimiento.objects.filter(
            espacio=espacio,
        )[:5],
        "google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED,
        "email_smtp_configured": email_smtp_configured,
        "foto_perfil_url": _foto_perfil_url(request.user),
    }
