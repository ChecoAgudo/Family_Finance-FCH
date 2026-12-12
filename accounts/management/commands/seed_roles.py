from getpass import getpass

from django.contrib.auth.password_validation import validate_password
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email

Usuario = get_user_model()


class Command(BaseCommand):
    help = "Crea un administrador inicial solicitando credenciales de forma interactiva."

    def handle(self, *args, **options):
        if Usuario.objects.filter(is_active=True, is_staff=True, rol=Usuario.Rol.ADMIN).exists():
            self.stdout.write(self.style.WARNING("Ya existe un administrador. No se creó ninguno nuevo."))
            return

        username = input("Nombre de usuario administrador: ").strip()
        email = input("Correo electrónico administrador: ").strip().lower()
        password = getpass("Contraseña segura: ")
        confirmation = getpass("Confirma la contraseña: ")
        if not username or not email or not password:
            raise CommandError("Usuario, correo y contraseña son obligatorios.")
        if password != confirmation:
            raise CommandError("Las contraseñas no coinciden.")
        if Usuario.objects.filter(username=username).exists():
            raise CommandError("Ya existe una cuenta con ese nombre de usuario.")
        if Usuario.objects.filter(email__iexact=email).exists():
            raise CommandError("Ya existe una cuenta con ese correo electrónico.")

        administrador = Usuario(username=username, email=email, rol=Usuario.Rol.ADMIN)
        try:
            validate_email(email)
            validate_password(password, user=administrador)
        except ValidationError as error:
            raise CommandError("; ".join(error.messages)) from error
        administrador = Usuario.objects.create_superuser(
            username=username,
            email=email,
            password=password,
            first_name="Administrador",
        )
        self.stdout.write(self.style.SUCCESS(f"Cuenta administradora '{administrador.username}' creada."))
