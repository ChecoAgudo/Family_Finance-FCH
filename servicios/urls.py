from django.urls import path

from . import views

app_name = "servicios"

urlpatterns = [
    path("", views.RegistroServicioListView.as_view(), name="registro_list"),
    path("nuevo/", views.RegistroServicioCreateView.as_view(), name="registro_create"),
]
