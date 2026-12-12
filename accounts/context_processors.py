from django.conf import settings

from .space_utils import espacio_actual, espacios_de_usuario


def espacios_financieros(request):
    email_smtp_configured = (
        settings.EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend"
        and bool(settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD)
    )
    if not request.user.is_authenticated:
        return {
            "google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED,
            "email_smtp_configured": email_smtp_configured,
        }
    return {
        "espacios_financieros": espacios_de_usuario(request.user),
        "espacio_actual": espacio_actual(request),
        "google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED,
        "email_smtp_configured": email_smtp_configured,
    }
