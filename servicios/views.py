from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView

from accounts.space_utils import espacio_actual
from .forms import RegistroServicioForm
from .models import RegistroServicio, TipoServicio


class RegistroServicioListView(LoginRequiredMixin, ListView):
    """
    Muestra una tarjeta-resumen por tipo de servicio (último monto, promedio
    de los últimos 3 meses y alerta si subió >10%), seguida del historial
    completo (filtrable por tipo).
    """

    model = RegistroServicio
    template_name = "servicios/registro_list.html"
    context_object_name = "registros"
    paginate_by = 20

    def get_queryset(self):
        espacio = espacio_actual(self.request)
        qs = super().get_queryset().filter(espacio=espacio)
        tipo = self.request.GET.get("tipo")
        if tipo in TipoServicio.values:
            qs = qs.filter(tipo=tipo)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        espacio = espacio_actual(self.request)
        resumen = []
        for valor, etiqueta in TipoServicio.choices:
            ultimo = (
                RegistroServicio.objects.filter(tipo=valor, espacio=espacio)
                .order_by("-anio", "-mes")
                .first()
            )
            promedio_3m = RegistroServicio.promedio_mensual(
                valor,
                espacio,
                meses=3,
                excluir_id=ultimo.id if ultimo else None,
            )
            resumen.append(
                {
                    "tipo": valor,
                    "etiqueta": etiqueta,
                    "ultimo": ultimo,
                    "promedio_3m": promedio_3m,
                }
            )
        ctx["resumen"] = resumen
        ctx["filtro_tipo"] = self.request.GET.get("tipo", "")
        return ctx


class RegistroServicioCreateView(LoginRequiredMixin, CreateView):
    model = RegistroServicio
    form_class = RegistroServicioForm
    template_name = "servicios/registro_form.html"
    success_url = reverse_lazy("servicios:registro_list")

    def form_valid(self, form):
        form.instance.espacio = espacio_actual(self.request)
        messages.success(self.request, "Registro de servicio guardado.")
        return super().form_valid(form)
