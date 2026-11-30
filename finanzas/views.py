from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView

from accounts.mixins import SoloAdminMixin

from .forms import MovimientoForm
from .models import Movimiento


class MovimientoListView(LoginRequiredMixin, ListView):
    """
    Historial de ingresos/egresos. Admin y Familiar ven el mismo historial
    (según la consigna), pero solo Admin puede eliminar registros.
    """

    model = Movimiento
    template_name = "finanzas/movimiento_list.html"
    context_object_name = "movimientos"
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset().select_related("categoria", "usuario")
        tipo = self.request.GET.get("tipo")
        if tipo in ("INGRESO", "EGRESO"):
            qs = qs.filter(tipo=tipo)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["saldo_familiar"] = Movimiento.saldo_familiar()
        ctx["filtro_tipo"] = self.request.GET.get("tipo", "")
        return ctx


class MovimientoCreateView(LoginRequiredMixin, CreateView):
    """Cualquier usuario logueado (Admin o Familiar) puede registrar movimientos."""

    model = Movimiento
    form_class = MovimientoForm
    template_name = "finanzas/movimiento_form.html"
    success_url = reverse_lazy("finanzas:movimiento_list")

    def form_valid(self, form):
        form.instance.usuario = self.request.user
        messages.success(self.request, "Movimiento registrado correctamente.")
        return super().form_valid(form)


class MovimientoDeleteView(SoloAdminMixin, DeleteView):
    """Solo Admin puede eliminar registros históricos (regla de la consigna)."""

    model = Movimiento
    template_name = "finanzas/movimiento_confirm_delete.html"
    success_url = reverse_lazy("finanzas:movimiento_list")

    def form_valid(self, form):
        messages.success(self.request, "Movimiento eliminado.")
        return super().form_valid(form)
