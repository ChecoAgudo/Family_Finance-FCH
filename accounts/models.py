import secrets

from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.db.models import Q

from family_finance.image_utils import comprimir_si_es_nuevo


class UsuarioManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("rol", "ADMIN")
        return super().create_superuser(username, email, password, **extra_fields)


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

    objects = UsuarioManager()

    class Meta:
        verbose_name = "Usuario"
        verbose_name_plural = "Usuarios"

    @property
    def es_admin(self) -> bool:
        return self.is_superuser or (self.is_staff and self.rol == self.Rol.ADMIN)

    @property
    def es_familiar(self) -> bool:
        return self.rol == self.Rol.FAMILIAR

    def __str__(self) -> str:
        return self.get_full_name() or self.username

    def save(self, *args, **kwargs):
        comprimir_si_es_nuevo(self, "avatar", max_ancho=512, calidad=85)
        super().save(*args, **kwargs)

    def get_rol_display(self) -> str:
        if self.es_admin:
            return "Administrador"
        return dict(self._meta.get_field("rol").choices).get(self.rol, self.rol)


class EspacioFinanciero(models.Model):
    class Tipo(models.TextChoices):
        PERSONAL = "PERSONAL", "Personal"
        GRUPAL = "GRUPAL", "Grupal"

    nombre = models.CharField(max_length=100)
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    propietario = models.ForeignKey(
        "accounts.Usuario",
        on_delete=models.PROTECT,
        related_name="espacios_propios",
    )
    codigo_invitacion = models.CharField(max_length=64, unique=True, null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    miembros = models.ManyToManyField(
        "accounts.Usuario",
        through="MembresiaEspacio",
        related_name="espacios_financieros",
    )

    class Meta:
        ordering = ["tipo", "nombre"]
        constraints = [
            models.UniqueConstraint(
                fields=["propietario"],
                condition=Q(tipo="PERSONAL"),
                name="un_espacio_personal_por_usuario",
            )
        ]

    def save(self, *args, **kwargs):
        if self.tipo == self.Tipo.GRUPAL and not self.codigo_invitacion:
            self.codigo_invitacion = secrets.token_urlsafe(32)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.nombre


class MembresiaEspacio(models.Model):
    class Rol(models.TextChoices):
        ADMINISTRADOR = "ADMINISTRADOR", "Administrador"
        MIEMBRO = "MIEMBRO", "Miembro"
        OBSERVADOR = "OBSERVADOR", "Observador"

    espacio = models.ForeignKey(
        EspacioFinanciero,
        on_delete=models.CASCADE,
        related_name="membresias",
    )
    usuario = models.ForeignKey(
        "accounts.Usuario",
        on_delete=models.CASCADE,
        related_name="membresias_espacio",
    )
    es_propietario = models.BooleanField(default=False)
    rol = models.CharField(
        max_length=14,
        choices=Rol.choices,
        default=Rol.OBSERVADOR,
    )
    unido_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["espacio", "usuario"],
                name="un_miembro_por_espacio",
            )
        ]

    def __str__(self) -> str:
        return f"{self.usuario} · {self.espacio}"


class NotificacionSistema(models.Model):
    usuario = models.ForeignKey(
        "accounts.Usuario",
        on_delete=models.CASCADE,
        related_name="notificaciones_sistema",
    )
    espacio = models.ForeignKey(
        EspacioFinanciero,
        on_delete=models.CASCADE,
        related_name="notificaciones_sistema",
    )
    mensaje = models.CharField(max_length=255)
    enlace = models.CharField(max_length=255, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)
    leida_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-creada_en"]
        verbose_name = "Notificación del sistema"
        verbose_name_plural = "Notificaciones del sistema"

    def __str__(self) -> str:
        return f"{self.usuario} · {self.mensaje}"
