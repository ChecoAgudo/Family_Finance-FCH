from .models import EspacioFinanciero, NotificacionSistema


def notificar_miembros(espacio, actor, mensaje, enlace=""):
    if espacio.tipo != EspacioFinanciero.Tipo.GRUPAL:
        return
    destinatarios = espacio.membresias.exclude(usuario_id=actor.pk).values_list(
        "usuario_id",
        flat=True,
    )
    NotificacionSistema.objects.bulk_create(
        [
            NotificacionSistema(
                usuario_id=usuario_id,
                espacio=espacio,
                mensaje=mensaje[:255],
                enlace=enlace,
            )
            for usuario_id in destinatarios
        ]
    )
