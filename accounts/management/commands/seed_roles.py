from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

Usuario = get_user_model()


class Command(BaseCommand):
    help = "Crea el usuario Administrador inicial si todavía no existe."

    def handle(self, *args, **options):
        if Usuario.objects.filter(rol=Usuario.Rol.ADMIN).exists():
            self.stdout.write(self.style.WARNING("Ya existe un administrador. No se creó ninguno nuevo."))
            return

        admin = Usuario.objects.create_user(
            username="admin",
            password="CambiarEsta123!",
            first_name="Administrador",
            rol=Usuario.Rol.ADMIN,
            is_staff=True,
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Usuario admin creado -> usuario: '{admin.username}' / contraseña temporal: 'CambiarEsta123!'. "
                "Cámbiala apenas inicies sesión."
            )
        )
