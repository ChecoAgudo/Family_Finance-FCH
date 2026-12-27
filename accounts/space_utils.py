from django.http import Http404
from django.shortcuts import get_object_or_404

from .models import EspacioFinanciero, MembresiaEspacio


SESSION_SPACE_KEY = "espacio_financiero_id"


def espacios_de_usuario(usuario):
    return EspacioFinanciero.objects.filter(membresias__usuario=usuario)


def espacio_actual(request):
    espacios = espacios_de_usuario(request.user)
    espacio = espacios.filter(pk=request.session.get(SESSION_SPACE_KEY)).first()
    if espacio is None:
        espacio = espacios.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        request.session[SESSION_SPACE_KEY] = espacio.pk
    return espacio


def espacio_accesible(request, pk):
    if not pk or not str(pk).isdigit():
        raise Http404
    return get_object_or_404(espacios_de_usuario(request.user), pk=pk)


def puede_editar_espacio(request):
    if not request.user.is_authenticated:
        return False
    espacio = espacio_actual(request)
    if espacio.tipo == EspacioFinanciero.Tipo.PERSONAL:
        return True
    membresia = MembresiaEspacio.objects.filter(
        espacio=espacio,
        usuario=request.user,
    ).first()
    return bool(
        membresia
        and membresia.rol in (
            MembresiaEspacio.Rol.ADMINISTRADOR,
            MembresiaEspacio.Rol.MIEMBRO,
        )
    )


def es_administrador_espacio(request, espacio):
    return MembresiaEspacio.objects.filter(
        espacio=espacio,
        usuario=request.user,
        rol=MembresiaEspacio.Rol.ADMINISTRADOR,
    ).exists()


def etiqueta_rol_espacio(request, espacio=None):
    espacio = espacio or espacio_actual(request)
    if espacio.tipo == EspacioFinanciero.Tipo.PERSONAL:
        return "Administrador" if request.user.es_admin else "Personal"
    membresia = MembresiaEspacio.objects.filter(
        espacio=espacio,
        usuario=request.user,
    ).first()
    return membresia.get_rol_display() if membresia else ""
