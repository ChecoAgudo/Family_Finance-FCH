from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render

from accounts.decorators import rol_requerido
from accounts.models import Usuario


@login_required
def home(request):
    """
    Pantalla temporal post-login, solo para confirmar que la autenticación
    y los permisos por rol funcionan. El dashboard real con tarjetas y
    gráficos Chart.js se construye en la Fase 5.
    """
    return render(request, "home.html")


@rol_requerido(Usuario.Rol.ADMIN)
def solo_admin_demo(request):
    """
    Vista de prueba: solo un usuario con rol ADMIN puede verla.
    Sirve para verificar en el navegador que un usuario FAMILIAR
    recibe un 403 (Permiso denegado) al intentar entrar aquí.
    """
    return HttpResponse(
        "<h1>Zona exclusiva de Administrador</h1>"
        "<p>Si ves este mensaje, los permisos por rol están funcionando "
        "correctamente.</p>"
        "<a href='/'>Volver al inicio</a>"
    )
