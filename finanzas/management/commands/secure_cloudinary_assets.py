from cloudinary import api, uploader
from cloudinary.exceptions import NotFound
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import Usuario
from inversiones.models import GastoOperativo, Venta
from servicios.models import RegistroServicio

from finanzas.models import Movimiento


MEDIA_FIELDS = (
    (Movimiento, "recibo"),
    (Usuario, "avatar"),
    (RegistroServicio, "comprobante"),
    (GastoOperativo, "comprobante"),
    (Venta, "comprobante"),
)


class Command(BaseCommand):
    help = "Migra imágenes Cloudinary existentes al tipo de entrega authenticated."

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Aplicar los cambios. Sin esta opción solo muestra cuántos archivos detectó.",
        )

    def handle(self, *args, **options):
        if not settings.USE_CLOUDINARY:
            raise CommandError("Activa USE_CLOUDINARY=True antes de migrar los archivos.")

        public_ids = set()
        for model, field_name in MEDIA_FIELDS:
            public_ids.update(
                model.objects.exclude(**{f"{field_name}__isnull": True})
                .exclude(**{field_name: ""})
                .values_list(field_name, flat=True)
            )

        if not options["apply"]:
            self.stdout.write(
                f"Simulación: se encontraron {len(public_ids)} archivos. "
                "Agrega --apply para migrarlos."
            )
            return

        migrados = 0
        existentes = 0
        for public_id in sorted(public_ids):
            recurso = None
            tipo_actual = None
            for tipo in ("upload", "private", "authenticated"):
                try:
                    recurso = api.resource(
                        public_id,
                        resource_type="image",
                        type=tipo,
                    )
                except NotFound:
                    continue
                tipo_actual = tipo
                break

            if recurso is None:
                raise CommandError(
                    f"No se encontró {public_id} en Cloudinary. "
                    "Si el archivo está en MEDIA_ROOT local, súbelo antes de migrar."
                )
            if tipo_actual == "authenticated":
                existentes += 1
                continue
            uploader.rename(
                public_id,
                public_id,
                type=tipo_actual,
                to_type="authenticated",
                resource_type="image",
                invalidate=True,
            )
            migrados += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Migración completada: {migrados} protegidos, {existentes} ya protegidos."
            )
        )
