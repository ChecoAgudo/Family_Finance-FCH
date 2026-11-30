from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def rol_requerido(*roles_permitidos):
    """
    Decorador para vistas basadas en función.
    Exige login y que request.user.rol esté entre los roles_permitidos.

    Uso:
        @rol_requerido(Usuario.Rol.ADMIN)
        def vista_solo_admin(request): ...
    """

    def decorador(vista):
        @login_required
        @wraps(vista)
        def _envoltura(request, *args, **kwargs):
            if request.user.rol not in roles_permitidos:
                raise PermissionDenied("No tienes permiso para acceder a esta sección.")
            return vista(request, *args, **kwargs)

        return _envoltura

    return decorador
