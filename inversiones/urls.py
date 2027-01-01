from django.urls import path

from . import views

app_name = "inversiones"

urlpatterns = [
    path("", views.InversionListView.as_view(), name="inversion_list"),
    path("nueva/", views.InversionCreateView.as_view(), name="inversion_create"),
    path("<int:pk>/editar/", views.InversionUpdateView.as_view(), name="inversion_update"),
    path("<int:pk>/", views.InversionDetailView.as_view(), name="inversion_detail"),
    path("<int:inversion_id>/gasto/", views.GastoOperativoCreateView.as_view(), name="gasto_create"),
    path("<int:inversion_id>/venta/", views.VentaCreateView.as_view(), name="venta_create"),
]
