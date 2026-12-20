from django.urls import path

from . import views

app_name = "gastos"

urlpatterns = [
    path("", views.GastoListView.as_view(), name="movimiento_list"),
    path("nuevo/", views.GastoCreateView.as_view(), name="movimiento_create"),
    path("<int:pk>/recibo/", views.GastoReceiptView.as_view(), name="movimiento_receipt"),
    path("<int:pk>/editar/", views.GastoUpdateView.as_view(), name="movimiento_update"),
    path("<int:pk>/eliminar/", views.GastoDeleteView.as_view(), name="movimiento_delete"),
]
