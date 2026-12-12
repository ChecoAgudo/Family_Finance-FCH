from django.conf import settings

from .space_utils import espacio_actual, espacios_de_usuario


def espacios_financieros(request):
    if not request.user.is_authenticated:
        return {"google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED}
    return {
        "espacios_financieros": espacios_de_usuario(request.user),
        "espacio_actual": espacio_actual(request),
        "google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED,
    }
