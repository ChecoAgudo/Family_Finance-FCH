import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def asignar_roles_existentes(apps, schema_editor):
    MembresiaEspacio = apps.get_model("accounts", "MembresiaEspacio")
    MembresiaEspacio.objects.filter(es_propietario=True).update(rol="ADMINISTRADOR")
    MembresiaEspacio.objects.filter(
        espacio__propietario_id=models.F("usuario_id"),
    ).update(rol="ADMINISTRADOR")
    MembresiaEspacio.objects.filter(rol="OBSERVADOR").update(rol="MIEMBRO")


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_alter_usuario_managers"),
    ]

    operations = [
        migrations.AddField(
            model_name="membresiaespacio",
            name="rol",
            field=models.CharField(
                choices=[
                    ("ADMINISTRADOR", "Administrador"),
                    ("MIEMBRO", "Miembro"),
                    ("OBSERVADOR", "Observador"),
                ],
                default="OBSERVADOR",
                max_length=14,
            ),
        ),
        migrations.RunPython(asignar_roles_existentes, migrations.RunPython.noop),
        migrations.CreateModel(
            name="NotificacionSistema",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("mensaje", models.CharField(max_length=255)),
                ("enlace", models.CharField(blank=True, max_length=255)),
                ("creada_en", models.DateTimeField(auto_now_add=True)),
                ("leida_en", models.DateTimeField(blank=True, null=True)),
                (
                    "espacio",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="notificaciones_sistema",
                        to="accounts.espaciofinanciero",
                    ),
                ),
                (
                    "usuario",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="notificaciones_sistema",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Notificación del sistema",
                "verbose_name_plural": "Notificaciones del sistema",
                "ordering": ["-creada_en"],
            },
        ),
    ]
