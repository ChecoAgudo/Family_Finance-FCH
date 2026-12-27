from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import EspacioFinanciero, MembresiaEspacio, Usuario


@receiver(post_save, sender=Usuario)
def crear_espacio_personal(sender, instance, created, **kwargs):
    if not created:
        return

    espacio, _ = EspacioFinanciero.objects.get_or_create(
        propietario=instance,
        tipo=EspacioFinanciero.Tipo.PERSONAL,
        defaults={"nombre": "Finanzas personales"},
    )
    MembresiaEspacio.objects.get_or_create(
        espacio=espacio,
        usuario=instance,
        defaults={
            "es_propietario": True,
            "rol": MembresiaEspacio.Rol.ADMINISTRADOR,
        },
    )
