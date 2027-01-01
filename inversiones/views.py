from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from accounts.mixins import EspacioEditableMixin
from accounts.notifications import notificar_miembros
from accounts.space_utils import espacio_actual

from .forms import GastoOperativoForm, InversionForm, VentaForm
from .models import GastoOperativo, Inversion, Venta


class InversionListView(LoginRequiredMixin, ListView):
    """Muestra las inversiones del espacio financiero activo."""

    model = Inversion
    template_name = "inversiones/inversion_list.html"
    context_object_name = "inversiones"

    def get_queryset(self):
        return super().get_queryset().filter(espacio=espacio_actual(self.request))


class InversionCreateView(LoginRequiredMixin, EspacioEditableMixin, CreateView):
    """Cualquier miembro puede crear inversiones en el espacio activo."""

    model = Inversion
    form_class = InversionForm
    template_name = "inversiones/inversion_form.html"
    success_url = reverse_lazy("inversiones:inversion_list")

    @transaction.atomic
    def form_valid(self, form):
        form.instance.responsable = self.request.user
        espacio = espacio_actual(self.request)
        form.instance.espacio = espacio
        messages.success(self.request, "Inversión registrada.")
        response = super().form_valid(form)
        notificar_miembros(
            espacio,
            self.request.user,
            f"{self.request.user.username} creó la inversión {self.object.nombre}.",
            reverse("inversiones:inversion_detail", args=[self.object.pk]),
        )
        return response


class InversionUpdateView(LoginRequiredMixin, EspacioEditableMixin, UpdateView):
    model = Inversion
    form_class = InversionForm
    template_name = "inversiones/inversion_form.html"

    def get_queryset(self):
        return super().get_queryset().filter(espacio=espacio_actual(self.request))

    def form_valid(self, form):
        messages.success(self.request, "Lote actualizado.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("inversiones:inversion_detail", args=[self.object.pk])


class InversionDetailView(LoginRequiredMixin, DetailView):
    model = Inversion
    template_name = "inversiones/inversion_detail.html"
    context_object_name = "inversion"

    def get_queryset(self):
        return super().get_queryset().filter(espacio=espacio_actual(self.request))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["gasto_form"] = GastoOperativoForm()
        ctx["venta_form"] = VentaForm()
        return ctx


class GastoOperativoCreateView(LoginRequiredMixin, EspacioEditableMixin, CreateView):
    model = GastoOperativo
    form_class = GastoOperativoForm
    http_method_names = ["post"]

    @transaction.atomic
    def form_valid(self, form):
        form.instance.inversion = get_object_or_404(
            Inversion,
            pk=self.kwargs["inversion_id"],
            espacio=espacio_actual(self.request),
        )
        messages.success(self.request, "Gasto operativo agregado.")
        response = super().form_valid(form)
        notificar_miembros(
            self.object.inversion.espacio,
            self.request.user,
            f"{self.request.user.username} agregó el gasto {self.object.concepto} "
            f"a {self.object.inversion.nombre}.",
            reverse("inversiones:inversion_detail", args=[self.object.inversion_id]),
        )
        return response

    def form_invalid(self, form):
        messages.error(self.request, "Revisa los datos del gasto operativo.")
        return redirect("inversiones:inversion_detail", pk=self.kwargs["inversion_id"])

    def get_success_url(self):
        return reverse("inversiones:inversion_detail", args=[self.kwargs["inversion_id"]])


class VentaCreateView(LoginRequiredMixin, EspacioEditableMixin, CreateView):
    model = Venta
    form_class = VentaForm
    http_method_names = ["post"]

    @transaction.atomic
    def form_valid(self, form):
        inversion = get_object_or_404(
            Inversion.objects.select_for_update(),
            pk=self.kwargs["inversion_id"],
            espacio=espacio_actual(self.request),
        )
        form.instance.inversion = inversion
        cantidad = form.cleaned_data["cantidad"]
        if inversion.unidades_disponibles is not None and cantidad > inversion.unidades_disponibles:
            form.add_error(
                "cantidad",
                f"Solo quedan {inversion.unidades_disponibles} unidades disponibles en este lote.",
            )
            return self.form_invalid(form)
        messages.success(self.request, "Venta registrada.")
        response = super().form_valid(form)
        notificar_miembros(
            self.object.inversion.espacio,
            self.request.user,
            f"{self.request.user.username} registró una venta en "
            f"{self.object.inversion.nombre} por Bs. {self.object.monto}.",
            reverse("inversiones:inversion_detail", args=[self.object.inversion_id]),
        )
        return response

    def form_invalid(self, form):
        errors = " ".join(
            error for error_list in form.errors.values() for error in error_list
        )
        messages.error(
            self.request,
            f"No se pudo registrar la venta. {errors or 'Revisa los datos ingresados.'}",
        )
        return redirect("inversiones:inversion_detail", pk=self.kwargs["inversion_id"])

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["inversion"] = get_object_or_404(
            Inversion,
            pk=self.kwargs["inversion_id"],
            espacio=espacio_actual(self.request),
        )
        return kwargs

    def get_success_url(self):
        return reverse("inversiones:inversion_detail", args=[self.kwargs["inversion_id"]])
