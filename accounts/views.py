from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseForbidden
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import CreateView

from .forms import CodigoInvitacionForm, EspacioGrupoForm, PerfilUsuarioForm, RegistroUsuarioForm
from .models import EspacioFinanciero, MembresiaEspacio, NotificacionSistema, Usuario
from .notifications import notificar_miembros
from .space_utils import (
    SESSION_SPACE_KEY,
    es_administrador_espacio,
    espacio_actual,
    espacio_accesible,
)


def _espacios_con_miembros(usuario):
    espacios = usuario.espacios_financieros.select_related("propietario").prefetch_related(
        Prefetch(
            "membresias",
            queryset=MembresiaEspacio.objects.select_related("usuario").order_by(
                "usuario__username"
            ),
            to_attr="miembros_ordenados",
        )
    )
    for espacio in espacios:
        espacio.puede_administrar = any(
            membresia.usuario_id == usuario.pk
            and membresia.rol == MembresiaEspacio.Rol.ADMINISTRADOR
            for membresia in espacio.miembros_ordenados
        )
    return espacios


def administrador_requerido(view):
    @wraps(view)
    @login_required
    def protegido(request, *args, **kwargs):
        if not request.user.es_admin:
            return HttpResponseForbidden("Se requiere una cuenta administradora.")
        return view(request, *args, **kwargs)

    return protegido


class RegistroUsuarioView(CreateView):
    form_class = RegistroUsuarioForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("dashboard")

    def form_valid(self, form):
        form.instance.rol = Usuario.Rol.FAMILIAR
        form.instance.is_staff = False
        form.instance.is_superuser = False
        response = super().form_valid(form)
        login(self.request, self.object, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(self.request, "Tu cuenta personal fue creada.")
        return response


@login_required
def editar_perfil(request):
    datos = request.POST if request.method == "POST" else None
    archivos = request.FILES if request.method == "POST" else None
    form = PerfilUsuarioForm(
        datos,
        archivos,
        instance=request.user,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Tu perfil se actualizó correctamente.")
        return redirect("accounts:perfil")
    return render(request, "accounts/perfil_form.html", {"form": form})


@login_required
def espacios_financieros(request):
    form_grupo = EspacioGrupoForm()
    form_invitacion = CodigoInvitacionForm()
    return render(
        request,
        "accounts/espacios.html",
        {
            "form_grupo": form_grupo,
            "form_invitacion": form_invitacion,
            "espacios": _espacios_con_miembros(request.user),
            "espacio_actual": espacio_actual(request),
        },
    )


@login_required
@transaction.atomic
def crear_espacio_grupal(request):
    if request.method != "POST":
        return redirect("accounts:espacios")
    form = EspacioGrupoForm(request.POST)
    if not form.is_valid():
        return render(
            request,
            "accounts/espacios.html",
            {
                "form_grupo": form,
                "form_invitacion": CodigoInvitacionForm(),
                "espacios": _espacios_con_miembros(request.user),
                "espacio_actual": espacio_actual(request),
            },
        )
    espacio = form.save(commit=False)
    espacio.propietario = request.user
    espacio.tipo = EspacioFinanciero.Tipo.GRUPAL
    espacio.save()
    MembresiaEspacio.objects.create(
        espacio=espacio,
        usuario=request.user,
        es_propietario=True,
        rol=MembresiaEspacio.Rol.ADMINISTRADOR,
    )
    request.session[SESSION_SPACE_KEY] = espacio.pk
    messages.success(request, "Grupo creado. Comparte su código de invitación con los miembros.")
    return redirect("accounts:espacios")


@login_required
@transaction.atomic
def unirse_a_espacio(request):
    if request.method != "POST":
        return redirect("accounts:espacios")
    form = CodigoInvitacionForm(request.POST)
    espacio = None
    if form.is_valid():
        espacio = EspacioFinanciero.objects.filter(
            tipo=EspacioFinanciero.Tipo.GRUPAL,
            codigo_invitacion=form.cleaned_data["codigo"].strip(),
        ).first()
        if espacio is None:
            form.add_error("codigo", "El código no es válido.")
    if espacio is None:
        return render(
            request,
            "accounts/espacios.html",
            {
                "form_grupo": EspacioGrupoForm(),
                "form_invitacion": form,
                "espacios": _espacios_con_miembros(request.user),
                "espacio_actual": espacio_actual(request),
            },
        )

    _, creada = MembresiaEspacio.objects.get_or_create(
        espacio=espacio,
        usuario=request.user,
        defaults={"rol": MembresiaEspacio.Rol.OBSERVADOR},
    )
    if creada:
        notificar_miembros(
            espacio,
            request.user,
            f"{request.user.username} se unió al espacio como Observador.",
            reverse("accounts:espacios"),
        )
        NotificacionSistema.objects.create(
            usuario=request.user,
            espacio=espacio,
            mensaje=f"Te uniste a {espacio.nombre} con el rol Observador.",
            enlace=reverse("accounts:espacios"),
        )
    request.session[SESSION_SPACE_KEY] = espacio.pk
    messages.success(request, f"Ya puedes acceder a las finanzas compartidas de {espacio.nombre}.")
    return redirect("accounts:espacios")


@login_required
@transaction.atomic
def cambiar_rol_membresia(request, espacio_id, membresia_id):
    if request.method != "POST":
        return redirect("accounts:espacios")
    espacio = get_object_or_404(
        EspacioFinanciero.objects.filter(membresias__usuario=request.user),
        pk=espacio_id,
        tipo=EspacioFinanciero.Tipo.GRUPAL,
    )
    if not es_administrador_espacio(request, espacio):
        return HttpResponseForbidden("Solo el administrador del espacio puede asignar roles.")

    membresia = get_object_or_404(
        MembresiaEspacio.objects.select_for_update().select_related("usuario"),
        pk=membresia_id,
        espacio=espacio,
    )
    rol_nuevo = request.POST.get("rol")
    if rol_nuevo not in MembresiaEspacio.Rol.values:
        messages.error(request, "El rol seleccionado no es válido.")
        return redirect("accounts:espacios")
    if membresia.usuario_id == espacio.propietario_id:
        messages.error(request, "No se puede cambiar el rol del propietario del espacio.")
        return redirect("accounts:espacios")
    if (
        membresia.rol == MembresiaEspacio.Rol.ADMINISTRADOR
        and rol_nuevo != MembresiaEspacio.Rol.ADMINISTRADOR
        and not MembresiaEspacio.objects.filter(
            espacio=espacio,
            rol=MembresiaEspacio.Rol.ADMINISTRADOR,
        ).exclude(pk=membresia.pk).exists()
    ):
        messages.error(request, "El espacio debe conservar al menos un administrador.")
        return redirect("accounts:espacios")

    if membresia.rol != rol_nuevo:
        membresia.rol = rol_nuevo
        membresia.save(update_fields=["rol"])
        mensaje = (
            f"{request.user.username} asignó el rol {membresia.get_rol_display()} "
            f"a {membresia.usuario.username}."
        )
        notificar_miembros(
            espacio,
            request.user,
            mensaje,
            reverse("accounts:espacios"),
        )
        messages.success(request, f"Rol actualizado para {membresia.usuario.username}.")
    return redirect("accounts:espacios")


@login_required
@transaction.atomic
def marcar_notificaciones_leidas(request):
    if request.method != "POST":
        return redirect("dashboard")
    NotificacionSistema.objects.filter(
        usuario=request.user,
        leida_en__isnull=True,
    ).update(leida_en=timezone.now())
    destino = request.POST.get("next", reverse_lazy("dashboard"))
    if not url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        destino = reverse_lazy("dashboard")
    return redirect(destino)


@login_required
def seleccionar_espacio(request):
    if request.method != "POST":
        return redirect("dashboard")
    espacio = espacio_accesible(request, request.POST.get("espacio_id"))
    request.session[SESSION_SPACE_KEY] = espacio.pk
    return redirect("dashboard")


@administrador_requerido
def administrar_cuentas(request):
    usuarios = Usuario.objects.order_by("username")
    return render(request, "accounts/usuarios.html", {"usuarios": usuarios})


@administrador_requerido
@transaction.atomic
def cambiar_estado_cuenta(request, pk):
    if request.method != "POST":
        return redirect("accounts:usuarios")
    usuario = get_object_or_404(Usuario.objects.select_for_update(), pk=pk)
    accion = request.POST.get("accion")
    if accion == "desactivar":
        if usuario.pk == request.user.pk or usuario.is_superuser:
            messages.error(request, "No puedes desactivar esta cuenta administradora.")
        elif usuario.es_admin and not Usuario.objects.filter(
            is_active=True,
            is_staff=True,
        ).exclude(pk=usuario.pk).exists():
            messages.error(request, "Debe permanecer al menos una cuenta administradora activa.")
        else:
            usuario.is_active = False
            usuario.save(update_fields=["is_active"])
            messages.success(request, "Cuenta desactivada; sus registros financieros se conservaron.")
    elif accion == "activar":
        usuario.is_active = True
        usuario.save(update_fields=["is_active"])
        messages.success(request, "Cuenta activada.")
    else:
        messages.error(request, "La operación solicitada no es válida.")
    return redirect("accounts:usuarios")
