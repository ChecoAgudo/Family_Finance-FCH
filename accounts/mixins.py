from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.http import HttpResponseForbidden
from django.shortcuts import redirect

from .models import Usuario
from .space_utils import puede_editar_espacio


class RolRequeridoMixin(LoginRequiredMixin, UserPassesTestMixin):
    """
    Mixin base para Class-Based Views: solo deja pasar a usuarios cuyo
    .rol esté en roles_permitidos. Si el usuario está logueado pero no
    tiene el rol, lo redirige al dashboard con un mensaje de error en
    vez de mostrar un 403 seco.
    """

    roles_permitidos: list[str] = []

    def test_func(self):
        return self.request.user.rol in self.roles_permitidos

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            messages.error(self.request, "No tienes permiso para acceder a esta sección.")
            return redirect("dashboard")
        return super().handle_no_permission()


class SoloAdminMixin(RolRequeridoMixin):
    roles_permitidos = [Usuario.Rol.ADMIN]


class FamiliarOAdminMixin(RolRequeridoMixin):
    roles_permitidos = [Usuario.Rol.ADMIN, Usuario.Rol.FAMILIAR]


class EspacioEditableMixin:
    def dispatch(self, request, *args, **kwargs):
        if not puede_editar_espacio(request):
            return HttpResponseForbidden(
                "El rol Observador solo permite consultar la información del espacio."
            )
        return super().dispatch(request, *args, **kwargs)
