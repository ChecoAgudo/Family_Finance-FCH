from django.urls import reverse_lazy

from finanzas.models import Categoria
from finanzas.views import (
    MovimientoCreateView,
    MovimientoDeleteView,
    MovimientoListView,
    MovimientoReceiptView,
    MovimientoUpdateView,
)


class GastoListView(MovimientoListView):
    tipo_movimiento = Categoria.Tipo.EGRESO
    namespace_movimiento = "gastos"
    etiqueta_movimiento = "gasto"


class GastoCreateView(MovimientoCreateView):
    tipo_movimiento = Categoria.Tipo.EGRESO
    namespace_movimiento = "gastos"
    etiqueta_movimiento = "gasto"
    success_url = reverse_lazy("gastos:movimiento_list")


class GastoUpdateView(MovimientoUpdateView):
    tipo_movimiento = Categoria.Tipo.EGRESO
    namespace_movimiento = "gastos"
    etiqueta_movimiento = "gasto"
    success_url = reverse_lazy("gastos:movimiento_list")


class GastoReceiptView(MovimientoReceiptView):
    tipo_movimiento = Categoria.Tipo.EGRESO
    namespace_movimiento = "gastos"
    etiqueta_movimiento = "gasto"


class GastoDeleteView(MovimientoDeleteView):
    tipo_movimiento = Categoria.Tipo.EGRESO
    namespace_movimiento = "gastos"
    etiqueta_movimiento = "gasto"
    success_url = reverse_lazy("gastos:movimiento_list")
