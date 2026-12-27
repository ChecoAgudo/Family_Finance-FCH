import mimetypes
from datetime import timedelta
from decimal import Decimal
from pathlib import PurePosixPath

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Sum
from django.http import FileResponse, Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from accounts.mixins import EspacioEditableMixin
from accounts.notifications import notificar_miembros
from accounts.space_utils import espacio_actual
from family_finance.storage import private_media_url

from .forms import MovimientoFiltroForm, MovimientoForm
from .models import Categoria, DOCUMENT_RECEIPT_EXTENSIONS, ActividadMovimiento, Movimiento


class MovimientoTipoMixin:
    tipo_movimiento = Categoria.Tipo.INGRESO
    namespace_movimiento = "finanzas"
    etiqueta_movimiento = "ingreso"

    def get_queryset(self):
        return super().get_queryset().filter(
            espacio=espacio_actual(self.request),
            tipo=self.tipo_movimiento,
        )

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        if "categoria" in form.fields:
            form.fields["categoria"].queryset = Categoria.objects.filter(
                tipo=self.tipo_movimiento
            )
        return form

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["tipo_movimiento"] = self.tipo_movimiento
        ctx["etiqueta_movimiento"] = self.etiqueta_movimiento
        ctx["titulo_modulo"] = (
            "Ingresos" if self.tipo_movimiento == Categoria.Tipo.INGRESO else "Gastos"
        )
        ctx["movimiento_urls"] = {
            nombre: f"{self.namespace_movimiento}:movimiento_{nombre}"
            for nombre in ("list", "create", "update", "delete", "receipt")
        }
        return ctx


class MovimientoListView(MovimientoTipoMixin, LoginRequiredMixin, ListView):
    """Historial del tipo de movimiento y actividad del espacio activo."""

    model = Movimiento
    template_name = "finanzas/movimiento_list.html"
    context_object_name = "movimientos"
    paginate_by = 20

    def get_filtro_form(self):
        if not hasattr(self, "_filtro_form"):
            self._filtro_form = MovimientoFiltroForm(
                self.request.GET or None,
                tipo_movimiento=self.tipo_movimiento,
            )
        return self._filtro_form

    def get_rango_periodo(self, filtros):
        periodo = filtros["periodo"]
        hoy = timezone.localdate()
        if periodo == "semanal":
            desde = hoy - timedelta(days=hoy.isoweekday() - 1)
            return desde, desde + timedelta(days=6)
        if periodo == "mensual":
            desde = hoy.replace(day=1)
            if desde.month == 12:
                siguiente_mes = desde.replace(year=desde.year + 1, month=1)
            else:
                siguiente_mes = desde.replace(month=desde.month + 1)
            return desde, siguiente_mes - timedelta(days=1)
        if periodo == "anual":
            return hoy.replace(month=1, day=1), hoy.replace(month=12, day=31)
        if periodo == "personalizado":
            return filtros["desde"], filtros["hasta"]
        return None, None

    def get_queryset(self):
        qs = super().get_queryset().select_related("categoria", "usuario")
        form = self.get_filtro_form()
        if not form.is_bound:
            return qs
        if not form.is_valid():
            return qs.none()

        filtros = form.cleaned_data
        categoria = filtros["categoria"]
        if categoria:
            qs = qs.filter(categoria=categoria)

        desde, hasta = self.get_rango_periodo(filtros)
        if desde and hasta:
            qs = qs.filter(fecha__gte=desde, fecha__lte=hasta)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        form = self.get_filtro_form()
        categorias = Categoria.objects.filter(tipo=self.tipo_movimiento).order_by("nombre")
        filtro_invalido = form.is_bound and not form.is_valid()
        parametros = self.request.GET.copy()
        parametros.pop("page", None)
        filtros_categoria = []
        categoria_seleccionada = None
        if form.is_valid():
            categoria_seleccionada = form.cleaned_data["categoria"]

        parametros.pop("categoria", None)
        if "periodo" not in parametros:
            parametros["periodo"] = "total"
        filtros_categoria.append(
            {
                "etiqueta": "Todas",
                "url": f"?{parametros.urlencode()}",
                "seleccionado": categoria_seleccionada is None,
            }
        )
        for categoria in categorias:
            parametros_categoria = parametros.copy()
            parametros_categoria["categoria"] = str(categoria.pk)
            filtros_categoria.append(
                {
                    "etiqueta": categoria.nombre,
                    "url": f"?{parametros_categoria.urlencode()}",
                    "seleccionado": categoria_seleccionada == categoria,
                }
            )

        parametros_formulario = self.request.GET.copy()
        parametros_formulario.pop("page", None)
        periodo_activo = "invalido" if filtro_invalido else "total"
        desde_periodo = hasta_periodo = None
        if form.is_valid():
            datos = form.cleaned_data
            periodo_activo = datos["periodo"] or "total"
            desde_periodo, hasta_periodo = self.get_rango_periodo(datos)
        filtro_periodo = (
            "Filtro no válido"
            if filtro_invalido
            else {
                "total": "Todo el tiempo",
                "semanal": "Esta semana",
                "mensual": "Este mes",
                "anual": "Este año",
                "personalizado": "Rango personalizado",
            }.get(periodo_activo, "Todo el tiempo")
        )
        accesos_periodo = [
            {"valor": "semanal", "etiqueta": "Esta Semana"},
            {"valor": "mensual", "etiqueta": "Este Mes"},
            {"valor": "anual", "etiqueta": "Este Año"},
        ]
        for acceso in accesos_periodo:
            acceso["seleccionado"] = periodo_activo == acceso["valor"]

        ctx["filtro_form"] = form
        ctx["filtros_categoria"] = filtros_categoria
        ctx["categoria_seleccionada"] = categoria_seleccionada
        ctx["filtro_periodo"] = filtro_periodo
        ctx["periodo_activo"] = periodo_activo
        ctx["periodo_desde"] = desde_periodo
        ctx["periodo_hasta"] = hasta_periodo
        ctx["periodo_dias"] = (
            (hasta_periodo - desde_periodo).days + 1
            if desde_periodo and hasta_periodo
            else None
        )
        ctx["accesos_periodo"] = accesos_periodo
        ctx["filtro_querystring"] = parametros_formulario.urlencode()
        ctx["filtro_invalido"] = filtro_invalido
        ctx["total_movimientos"] = None
        if not filtro_invalido:
            ctx["total_movimientos"] = (
                self.object_list.aggregate(total=Sum("monto"))["total"] or Decimal("0.00")
            )
        return ctx


class MovimientoCreateView(
    MovimientoTipoMixin,
    LoginRequiredMixin,
    EspacioEditableMixin,
    CreateView,
):
    """Registra movimientos del tipo asignado a cada módulo."""

    model = Movimiento
    form_class = MovimientoForm
    template_name = "finanzas/movimiento_form.html"
    success_url = reverse_lazy("finanzas:movimiento_list")

    @transaction.atomic
    def form_valid(self, form):
        form.instance.usuario = self.request.user
        form.instance.espacio = espacio_actual(self.request)
        messages.success(
            self.request,
            f"{self.etiqueta_movimiento.capitalize()} registrado correctamente.",
        )
        response = super().form_valid(form)
        detalle = _detalle_movimiento(self.object)
        notificar_miembros(
            self.object.espacio,
            self.request.user,
            f"{self.request.user.username} registró {self.etiqueta_movimiento}: {detalle}.",
            reverse(f"{self.namespace_movimiento}:movimiento_list"),
        )
        return response


class MovimientoUpdateView(
    MovimientoTipoMixin,
    LoginRequiredMixin,
    EspacioEditableMixin,
    UpdateView,
):
    """Un miembro puede editar movimientos del tipo y espacio activos."""

    model = Movimiento
    form_class = MovimientoForm
    template_name = "finanzas/movimiento_form.html"
    success_url = reverse_lazy("finanzas:movimiento_list")

    def form_valid(self, form):
        cambios = False
        for name, field in form.fields.items():
            nuevo_valor = form.cleaned_data[name]
            valor_actual = form.initial.get(name, getattr(self.object, name))
            if isinstance(field, forms.FileField):
                nuevo_valor = getattr(nuevo_valor, "name", nuevo_valor) or None
                valor_actual = getattr(valor_actual, "name", valor_actual) or None
            else:
                valor_actual = field.to_python(valor_actual)
            if nuevo_valor != valor_actual:
                cambios = True
                break

        if not cambios:
            return HttpResponseRedirect(self.get_success_url())

        with transaction.atomic():
            self.object = form.save()
            ActividadMovimiento.objects.create(
                espacio=self.object.espacio,
                accion=ActividadMovimiento.Accion.EDITADO,
                actor=self.request.user.username,
                detalle=_detalle_movimiento(self.object),
            )
            notificar_miembros(
                self.object.espacio,
                self.request.user,
                f"{self.request.user.username} editó {self.etiqueta_movimiento}: "
                f"{_detalle_movimiento(self.object)}.",
                reverse(f"{self.namespace_movimiento}:movimiento_list"),
            )
        messages.success(
            self.request,
            f"{self.etiqueta_movimiento.capitalize()} actualizado correctamente.",
        )
        return HttpResponseRedirect(self.get_success_url())


class MovimientoReceiptView(MovimientoTipoMixin, LoginRequiredMixin, View):
    """Entrega comprobantes del tipo asignado solo a miembros del espacio activo."""

    def get(self, request, pk):
        movimiento = get_object_or_404(
            Movimiento.objects.filter(
                espacio=espacio_actual(request),
                tipo=self.tipo_movimiento,
            ),
            pk=pk,
        )
        if not movimiento.recibo:
            raise Http404
        extension = PurePosixPath(movimiento.recibo.name).suffix.lower()
        es_imagen = not extension or extension not in DOCUMENT_RECEIPT_EXTENSIONS
        resource_type = "image" if es_imagen else "raw"
        if settings.USE_CLOUDINARY:
            return HttpResponseRedirect(
                private_media_url(
                    movimiento.recibo.name,
                    extension.lstrip(".") or "jpg",
                    resource_type=resource_type,
                )
            )
        content_type = mimetypes.guess_type(movimiento.recibo.name)[0] or (
            "image/jpeg" if es_imagen else "application/octet-stream"
        )
        response = FileResponse(
            movimiento.recibo.open("rb"),
            content_type=content_type,
            as_attachment=extension == ".docx",
            filename=PurePosixPath(movimiento.recibo.name).name,
        )
        response["X-Content-Type-Options"] = "nosniff"
        return response


class MovimientoDeleteView(
    MovimientoTipoMixin,
    LoginRequiredMixin,
    EspacioEditableMixin,
    DeleteView,
):
    """Un miembro puede eliminar movimientos del tipo y espacio activos."""

    model = Movimiento
    template_name = "finanzas/movimiento_confirm_delete.html"
    success_url = reverse_lazy("finanzas:movimiento_list")

    def form_valid(self, form):
        with transaction.atomic():
            espacio = self.object.espacio
            detalle = _detalle_movimiento(self.object)
            ActividadMovimiento.objects.create(
                espacio=espacio,
                accion=ActividadMovimiento.Accion.ELIMINADO,
                actor=self.request.user.username,
                detalle=detalle,
            )
            response = super().form_valid(form)
            notificar_miembros(
                espacio,
                self.request.user,
                f"{self.request.user.username} eliminó {self.etiqueta_movimiento}: {detalle}.",
                reverse(f"{self.namespace_movimiento}:movimiento_list"),
            )
        messages.success(self.request, f"{self.etiqueta_movimiento.capitalize()} eliminado.")
        return response


def _detalle_movimiento(movimiento):
    detalle = (
        f"{movimiento.categoria.nombre} · Bs. {movimiento.monto} · "
        f"{movimiento.fecha:%d/%m/%Y}"
    )
    if movimiento.descripcion:
        detalle = f"{detalle} · {movimiento.descripcion}"
    return detalle[:255]
