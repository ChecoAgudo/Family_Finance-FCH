from django.http import Http404
from django.shortcuts import get_object_or_404

from .models import EspacioFinanciero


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
