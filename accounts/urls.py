from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("registro/", views.RegistroUsuarioView.as_view(), name="registro"),
    path("perfil/", views.editar_perfil, name="perfil"),
    path("espacios/", views.espacios_financieros, name="espacios"),
    path("espacios/crear/", views.crear_espacio_grupal, name="crear_espacio"),
    path("espacios/unirse/", views.unirse_a_espacio, name="unirse_espacio"),
    path("espacios/seleccionar/", views.seleccionar_espacio, name="seleccionar_espacio"),
    path("administracion/usuarios/", views.administrar_cuentas, name="usuarios"),
    path(
        "administracion/usuarios/<int:pk>/estado/",
        views.cambiar_estado_cuenta,
        name="cambiar_estado_cuenta",
    ),
]
