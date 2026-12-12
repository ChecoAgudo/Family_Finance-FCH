import json
from datetime import date
from decimal import Decimal

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import EspacioFinanciero, MembresiaEspacio, Usuario
from finanzas.models import Categoria, Movimiento
from inversiones.models import Inversion
from servicios.models import RegistroServicio, TipoServicio


@override_settings(STATICFILES_STORAGE="django.contrib.staticfiles.storage.StaticFilesStorage")
class AccountsAndSpacesTests(TestCase):
    def crear_usuario(self, username, **kwargs):
        return Usuario.objects.create_user(
            username=username,
            password="Segura-29!Clave",
            **kwargs,
        )

    def crear_movimiento(self, usuario, espacio, categoria, monto):
        return Movimiento.objects.create(
            categoria=categoria,
            usuario=usuario,
            espacio=espacio,
            monto=Decimal(monto),
            fecha=timezone.localdate(),
        )

    def test_signup_creates_a_private_personal_space_without_admin_permissions(self):
        response = self.client.post(
            reverse("accounts:registro"),
            {
                "username": "nueva-cuenta",
                "first_name": "Nueva",
                "last_name": "Persona",
                "email": "nueva@example.com",
                "password1": "UnaClave-92!Segura",
                "password2": "UnaClave-92!Segura",
            },
        )

        self.assertRedirects(response, reverse("dashboard"))
        usuario = Usuario.objects.get(username="nueva-cuenta")
        espacio = usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        self.assertEqual(espacio.propietario_id, usuario.pk)
        self.assertEqual(usuario.rol, Usuario.Rol.FAMILIAR)
        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)

    @override_settings(GOOGLE_OAUTH_ENABLED=False)
    def test_login_explains_when_google_oauth_is_not_configured(self):
        response = self.client.get(reverse("login"))

        self.assertContains(response, "Google aún no está configurado")

    @override_settings(
        GOOGLE_OAUTH_ENABLED=True,
        SOCIALACCOUNT_PROVIDERS={
            "google": {
                "APPS": [
                    {"client_id": "test-client", "secret": "test-secret", "key": ""}
                ],
                "SCOPE": ["profile", "email"],
            }
        },
    )
    def test_login_offers_google_when_oauth_is_configured(self):
        response = self.client.get(reverse("login"))

        self.assertContains(response, "Continuar con Google")
        self.assertContains(response, "/oauth/google/login/")
        inicio_oauth = self.client.post("/oauth/google/login/")
        self.assertEqual(inicio_oauth.status_code, 302)
        self.assertTrue(inicio_oauth["Location"].startswith("https://accounts.google.com/"))

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_sends_email_for_an_active_local_account(self):
        self.crear_usuario("recuperacion", email="persona@example.com")

        response = self.client.post(
            reverse("password_reset"),
            {"email": "persona@example.com"},
        )

        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["persona@example.com"])

    def test_group_data_is_visible_only_to_members_and_selected_space(self):
        propietario = self.crear_usuario("propietario")
        miembro = self.crear_usuario("miembro")
        externo = self.crear_usuario("externo")
        espacio_personal = propietario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        espacio_grupal = EspacioFinanciero.objects.create(
            nombre="Casa",
            tipo=EspacioFinanciero.Tipo.GRUPAL,
            propietario=propietario,
        )
        MembresiaEspacio.objects.create(
            espacio=espacio_grupal,
            usuario=propietario,
            es_propietario=True,
        )
        MembresiaEspacio.objects.create(espacio=espacio_grupal, usuario=miembro)
        categoria = Categoria.objects.create(nombre="Ingreso grupo", tipo=Categoria.Tipo.INGRESO)
        self.crear_movimiento(propietario, espacio_personal, categoria, "500.00")
        self.crear_movimiento(propietario, espacio_grupal, categoria, "75.00")

        self.client.force_login(miembro)
        response = self.client.get(reverse("dashboard"))
        datos_personales = json.loads(response.context["chart_ingresos_egresos"])
        self.assertEqual(datos_personales["ingresos"][-1], 0.0)

        self.client.post(
            reverse("accounts:seleccionar_espacio"),
            {"espacio_id": espacio_grupal.pk},
        )
        response = self.client.get(reverse("dashboard"))
        datos_grupales = json.loads(response.context["chart_ingresos_egresos"])
        self.assertEqual(datos_grupales["ingresos"][-1], 75.0)

        self.client.force_login(externo)
        respuesta_ajena = self.client.post(
            reverse("accounts:seleccionar_espacio"),
            {"espacio_id": espacio_grupal.pk},
        )
        self.assertEqual(respuesta_ajena.status_code, 404)

    def test_group_can_be_created_and_joined_with_an_invitation_code(self):
        propietario = self.crear_usuario("creador")
        miembro = self.crear_usuario("invitado")
        self.client.force_login(propietario)

        response = self.client.post(
            reverse("accounts:crear_espacio"),
            {"nombre": "Finanzas compartidas"},
        )

        self.assertRedirects(response, reverse("accounts:espacios"))
        grupo = propietario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.GRUPAL)
        self.assertTrue(grupo.codigo_invitacion)
        self.client.force_login(miembro)
        response = self.client.post(
            reverse("accounts:unirse_espacio"),
            {"codigo": grupo.codigo_invitacion},
        )

        self.assertRedirects(response, reverse("accounts:espacios"))
        self.assertTrue(grupo.miembros.filter(pk=miembro.pk).exists())

    def test_finance_lists_and_investment_details_are_scoped_to_the_active_space(self):
        propietario = self.crear_usuario("dueño")
        externo = self.crear_usuario("externo-finanzas")
        espacio = propietario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        categoria = Categoria.objects.create(nombre="Gasto de prueba", tipo=Categoria.Tipo.EGRESO)
        self.crear_movimiento(propietario, espacio, categoria, "30.00")
        RegistroServicio.objects.create(
            tipo=TipoServicio.LUZ,
            espacio=espacio,
            monto=Decimal("40.00"),
            mes=timezone.localdate().month,
            anio=timezone.localdate().year,
        )
        inversion = Inversion.objects.create(
            nombre="Lote privado",
            capital_invertido=Decimal("200.00"),
            fecha_compra=date(2026, 12, 1),
            responsable=propietario,
            espacio=espacio,
        )
        self.client.force_login(externo)

        respuesta_movimientos = self.client.get(reverse("finanzas:movimiento_list"))
        respuesta_servicios = self.client.get(reverse("servicios:registro_list"))
        respuesta_inversiones = self.client.get(reverse("inversiones:inversion_list"))
        respuesta_detalle = self.client.get(
            reverse("inversiones:inversion_detail", args=[inversion.pk])
        )

        self.assertEqual(len(respuesta_movimientos.context["movimientos"]), 0)
        self.assertEqual(len(respuesta_servicios.context["registros"]), 0)
        self.assertEqual(len(respuesta_inversiones.context["inversiones"]), 0)
        self.assertEqual(respuesta_detalle.status_code, 404)

    def test_administrator_deactivates_account_without_deleting_financial_records(self):
        administrador = self.crear_usuario(
            "administrador",
            rol=Usuario.Rol.ADMIN,
            is_staff=True,
        )
        usuario = self.crear_usuario("usuario")
        espacio = usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        categoria = Categoria.objects.create(nombre="Gasto personal", tipo=Categoria.Tipo.EGRESO)
        movimiento = self.crear_movimiento(usuario, espacio, categoria, "12.00")
        self.client.force_login(administrador)

        response = self.client.post(
            reverse("accounts:cambiar_estado_cuenta", args=[usuario.pk]),
            {"accion": "desactivar"},
        )

        self.assertRedirects(response, reverse("accounts:usuarios"))
        usuario.refresh_from_db()
        self.assertFalse(usuario.is_active)
        self.assertTrue(Movimiento.objects.filter(pk=movimiento.pk).exists())
