import mimetypes
from pathlib import PurePosixPath

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from accounts.space_utils import espacio_actual
from family_finance.storage import private_media_url

from .forms import MovimientoForm
from .models import DOCUMENT_RECEIPT_EXTENSIONS, ActividadMovimiento, Movimiento


class MovimientoListView(LoginRequiredMixin, ListView):
    """Historial de movimientos y actividad reciente del espacio activo."""

    model = Movimiento
    template_name = "finanzas/movimiento_list.html"
    context_object_name = "movimientos"
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset().filter(espacio=espacio_actual(self.request)).select_related(
            "categoria",
            "usuario",
        )
        tipo = self.request.GET.get("tipo")
        if tipo in ("INGRESO", "EGRESO"):
            qs = qs.filter(tipo=tipo)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["saldo_familiar"] = Movimiento.saldo_familiar(espacio_actual(self.request))
        ctx["filtro_tipo"] = self.request.GET.get("tipo", "")
        ctx["actividad_movimientos"] = ActividadMovimiento.objects.filter(
            espacio=espacio_actual(self.request)
        )[:10]
        return ctx


class MovimientoCreateView(LoginRequiredMixin, CreateView):
    """Cualquier usuario logueado (Admin o Familiar) puede registrar movimientos."""

    model = Movimiento
    form_class = MovimientoForm
    template_name = "finanzas/movimiento_form.html"
    success_url = reverse_lazy("finanzas:movimiento_list")

    def form_valid(self, form):
        form.instance.usuario = self.request.user
        form.instance.espacio = espacio_actual(self.request)
        messages.success(self.request, "Movimiento registrado correctamente.")
        return super().form_valid(form)


class MovimientoUpdateView(LoginRequiredMixin, UpdateView):
    """Un miembro puede editar movimientos del espacio financiero activo."""

    model = Movimiento
    form_class = MovimientoForm
    template_name = "finanzas/movimiento_form.html"
    success_url = reverse_lazy("finanzas:movimiento_list")

    def get_queryset(self):
        return super().get_queryset().filter(espacio=espacio_actual(self.request))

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
        messages.success(self.request, "Movimiento actualizado correctamente.")
        return HttpResponseRedirect(self.get_success_url())


class MovimientoReceiptView(LoginRequiredMixin, View):
    """Entrega recibos solo a miembros del espacio financiero activo."""

    def get(self, request, pk):
        movimiento = get_object_or_404(
            Movimiento.objects.filter(espacio=espacio_actual(request)),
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


class MovimientoDeleteView(LoginRequiredMixin, DeleteView):
    """Cualquier miembro puede eliminar movimientos del espacio activo."""

    model = Movimiento
    template_name = "finanzas/movimiento_confirm_delete.html"
    success_url = reverse_lazy("finanzas:movimiento_list")

    def get_queryset(self):
        return super().get_queryset().filter(espacio=espacio_actual(self.request))

    def form_valid(self, form):
        with transaction.atomic():
            ActividadMovimiento.objects.create(
                espacio=self.object.espacio,
                accion=ActividadMovimiento.Accion.ELIMINADO,
                actor=self.request.user.username,
                detalle=_detalle_movimiento(self.object),
            )
            response = super().form_valid(form)
        messages.success(self.request, "Movimiento eliminado.")
        return response


def _detalle_movimiento(movimiento):
    detalle = (
        f"{movimiento.categoria.nombre} · Bs. {movimiento.monto} · "
        f"{movimiento.fecha:%d/%m/%Y}"
    )
    if movimiento.descripcion:
        detalle = f"{detalle} · {movimiento.descripcion}"
    return detalle[:255]
