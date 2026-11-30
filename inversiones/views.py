from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, ListView

from accounts.mixins import SoloAdminMixin

from .forms import GastoOperativoForm, InversionForm, VentaForm
from .models import GastoOperativo, Inversion, Venta


class InversionListView(LoginRequiredMixin, ListView):
    """Cualquier usuario logueado puede ver las inversiones y su rentabilidad."""

    model = Inversion
    template_name = "inversiones/inversion_list.html"
    context_object_name = "inversiones"


class InversionCreateView(SoloAdminMixin, CreateView):
    """Solo Admin abre nuevos lotes de inversión (regla de la consigna)."""

    model = Inversion
    form_class = InversionForm
    template_name = "inversiones/inversion_form.html"
    success_url = reverse_lazy("inversiones:inversion_list")

    def form_valid(self, form):
        form.instance.responsable = self.request.user
        messages.success(self.request, "Inversión registrada.")
        return super().form_valid(form)


class InversionDetailView(LoginRequiredMixin, DetailView):
    model = Inversion
    template_name = "inversiones/inversion_detail.html"
    context_object_name = "inversion"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["gasto_form"] = GastoOperativoForm()
        ctx["venta_form"] = VentaForm()
        return ctx


class GastoOperativoCreateView(LoginRequiredMixin, CreateView):
    model = GastoOperativo
    form_class = GastoOperativoForm
    http_method_names = ["post"]

    def form_valid(self, form):
        form.instance.inversion_id = self.kwargs["inversion_id"]
        messages.success(self.request, "Gasto operativo agregado.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Revisa los datos del gasto operativo.")
        return redirect("inversiones:inversion_detail", pk=self.kwargs["inversion_id"])

    def get_success_url(self):
        return reverse("inversiones:inversion_detail", args=[self.kwargs["inversion_id"]])


class VentaCreateView(LoginRequiredMixin, CreateView):
    model = Venta
    form_class = VentaForm
    http_method_names = ["post"]

    def form_valid(self, form):
        form.instance.inversion_id = self.kwargs["inversion_id"]
        messages.success(self.request, "Venta registrada.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Revisa los datos de la venta.")
        return redirect("inversiones:inversion_detail", pk=self.kwargs["inversion_id"])

    def get_success_url(self):
        return reverse("inversiones:inversion_detail", args=[self.kwargs["inversion_id"]])
