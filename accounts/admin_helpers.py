from .space_utils import espacio_actual, espacios_de_usuario


class EspacioAdminMixin:
    def get_queryset(self, request):
        return super().get_queryset(request).filter(espacio=espacio_actual(request))

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "espacio":
            kwargs["queryset"] = espacios_de_usuario(request.user)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
