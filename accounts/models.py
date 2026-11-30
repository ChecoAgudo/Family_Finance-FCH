from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    """
    Usuario del sistema familiar.
    Extiende el modelo de autenticación de Django para incorporar
    el rol (Administrador / Familiar) que define los permisos.
    """

    class Rol(models.TextChoices):
        ADMIN = "ADMIN", "Administrador"
        FAMILIAR = "FAMILIAR", "Familiar"

    rol = models.CharField(
        max_length=10,
        choices=Rol.choices,
        default=Rol.FAMILIAR,
        help_text="Define el nivel de permisos dentro del sistema.",
    )
    telefono = models.CharField(max_length=20, blank=True)
    fecha_nacimiento = models.DateField(null=True, blank=True)
    avatar = models.ImageField(upload_to="avatares/", null=True, blank=True)

    class Meta:
        verbose_name = "Usuario"
        verbose_name_plural = "Usuarios"

    @property
    def es_admin(self) -> bool:
        return self.rol == self.Rol.ADMIN

    @property
    def es_familiar(self) -> bool:
        return self.rol == self.Rol.FAMILIAR

    def __str__(self) -> str:
        return self.get_full_name() or self.username
