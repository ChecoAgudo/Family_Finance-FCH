from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView

from .forms import CodigoInvitacionForm, EspacioGrupoForm, PerfilUsuarioForm, RegistroUsuarioForm
from .models import EspacioFinanciero, MembresiaEspacio, Usuario
from .space_utils import SESSION_SPACE_KEY, espacio_actual, espacio_accesible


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
    espacios = request.user.espacios_financieros.select_related("propietario").prefetch_related(
        "membresias__usuario"
    )
    return render(
        request,
        "accounts/espacios.html",
        {
            "form_grupo": form_grupo,
            "form_invitacion": form_invitacion,
            "espacios": espacios,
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
                "espacios": request.user.espacios_financieros.select_related("propietario"),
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
                "espacios": request.user.espacios_financieros.select_related("propietario"),
                "espacio_actual": espacio_actual(request),
            },
        )

    MembresiaEspacio.objects.get_or_create(espacio=espacio, usuario=request.user)
    request.session[SESSION_SPACE_KEY] = espacio.pk
    messages.success(request, f"Ya puedes acceder a las finanzas compartidas de {espacio.nombre}.")
    return redirect("accounts:espacios")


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
