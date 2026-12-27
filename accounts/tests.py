import json
from io import BytesIO, StringIO
from tempfile import TemporaryDirectory
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from allauth.socialaccount.models import SocialAccount
from django.core import mail
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import EspacioFinanciero, MembresiaEspacio, NotificacionSistema, Usuario
from finanzas.models import ActividadMovimiento, Categoria, Movimiento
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
        self.assertContains(self.client.get(reverse("dashboard")), "Personal")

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

    def test_user_can_update_basic_profile_fields_without_changing_account_access(self):
        usuario = self.crear_usuario(
            "perfil-editable",
            email="perfil@example.com",
            rol=Usuario.Rol.FAMILIAR,
        )
        self.client.force_login(usuario)

        response = self.client.post(
            reverse("accounts:perfil"),
            {
                "first_name": "Ana",
                "last_name": "Pérez",
                "telefono": "555-0101",
                "fecha_nacimiento": "1990-05-06",
            },
        )

        self.assertRedirects(response, reverse("accounts:perfil"))
        usuario.refresh_from_db()
        self.assertEqual(usuario.first_name, "Ana")
        self.assertEqual(usuario.last_name, "Pérez")
        self.assertEqual(usuario.telefono, "555-0101")
        self.assertEqual(usuario.fecha_nacimiento, date(1990, 5, 6))
        self.assertEqual(usuario.username, "perfil-editable")
        self.assertEqual(usuario.email, "perfil@example.com")
        self.assertEqual(usuario.rol, Usuario.Rol.FAMILIAR)

    def test_google_profile_photo_is_used_when_no_custom_avatar_exists(self):
        usuario = self.crear_usuario("perfil-google")
        foto_google = "https://lh3.googleusercontent.com/a/perfil"
        SocialAccount.objects.create(
            user=usuario,
            provider="google",
            uid="google-perfil",
            extra_data={"picture": foto_google},
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse("accounts:perfil"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["foto_perfil_url"], foto_google)
        self.assertContains(response, foto_google)

    def test_profile_photo_upload_is_compressed_and_used_instead_of_google_photo(self):
        usuario = self.crear_usuario("perfil-foto")
        foto_google = "https://lh3.googleusercontent.com/a/perfil-foto"
        SocialAccount.objects.create(
            user=usuario,
            provider="google",
            uid="google-perfil-foto",
            extra_data={"picture": foto_google},
        )
        self.client.force_login(usuario)
        buffer = BytesIO()
        Image.new("RGB", (640, 640), color="blue").save(buffer, format="PNG")
        imagen = SimpleUploadedFile("perfil.png", buffer.getvalue(), content_type="image/png")

        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.client.post(
                reverse("accounts:perfil"),
                {
                    "first_name": "Foto",
                    "last_name": "",
                    "telefono": "",
                    "fecha_nacimiento": "",
                    "avatar": imagen,
                },
            )

            self.assertRedirects(response, reverse("accounts:perfil"))
            usuario.refresh_from_db()
            self.assertTrue(usuario.avatar.name.endswith(".jpg"))
            with Image.open(usuario.avatar.path) as avatar:
                self.assertEqual(avatar.size, (512, 512))

            response = self.client.get(reverse("accounts:perfil"))
            self.assertContains(response, usuario.avatar.url)
            self.assertNotContains(response, foto_google)

    def test_profile_photo_ignores_non_google_image_urls(self):
        usuario = self.crear_usuario("perfil-url-insegura")
        foto_no_segura = "https://googleusercontent.com.evil.example/foto"
        SocialAccount.objects.create(
            user=usuario,
            provider="google",
            uid="google-perfil-url-insegura",
            extra_data={"picture": foto_no_segura},
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse("accounts:perfil"))

        self.assertIsNone(response.context["foto_perfil_url"])
        self.assertNotContains(response, foto_no_segura)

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
            rol=MembresiaEspacio.Rol.ADMINISTRADOR,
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
        self.assertEqual(
            grupo.membresias.get(usuario=miembro).rol,
            MembresiaEspacio.Rol.OBSERVADOR,
        )

    def test_observer_is_read_only_and_group_admin_can_assign_member_role(self):
        propietario = self.crear_usuario("propietario-roles")
        invitado = self.crear_usuario(
            "observador-roles",
            first_name="Ana",
            last_name="Ejemplo",
        )
        self.client.force_login(propietario)
        self.client.post(
            reverse("accounts:crear_espacio"),
            {"nombre": "Roles compartidos"},
        )
        espacio = propietario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.GRUPAL)
        self.assertEqual(
            espacio.membresias.get(usuario=propietario).rol,
            MembresiaEspacio.Rol.ADMINISTRADOR,
        )
        self.assertContains(self.client.get(reverse("dashboard")), "Administrador")

        self.client.force_login(invitado)
        self.client.post(
            reverse("accounts:unirse_espacio"),
            {"codigo": espacio.codigo_invitacion},
        )
        membresia = espacio.membresias.get(usuario=invitado)
        self.assertEqual(membresia.rol, MembresiaEspacio.Rol.OBSERVADOR)
        self.assertContains(self.client.get(reverse("dashboard")), "Observador")
        self.assertEqual(
            self.client.get(reverse("finanzas:movimiento_create")).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse("finanzas:movimiento_create"), {}).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("finanzas:movimiento_list")).status_code,
            200,
        )

        self.client.force_login(propietario)
        pagina_espacios = self.client.get(reverse("accounts:espacios"))
        self.assertContains(pagina_espacios, "@observador-roles")
        self.assertContains(pagina_espacios, "Ana Ejemplo")
        self.assertContains(pagina_espacios, "Observador")
        self.assertContains(pagina_espacios, "notification-count")
        self.assertEqual(
            NotificacionSistema.objects.filter(
                usuario=propietario,
                espacio=espacio,
                leida_en__isnull=True,
            ).count(),
            1,
        )
        self.client.post(
            reverse("accounts:cambiar_rol_membresia", args=[espacio.pk, membresia.pk]),
            {"rol": MembresiaEspacio.Rol.MIEMBRO},
        )
        membresia.refresh_from_db()
        self.assertEqual(membresia.rol, MembresiaEspacio.Rol.MIEMBRO)
        respuesta_leidas = self.client.post(
            reverse("accounts:marcar_notificaciones_leidas"),
            {"next": reverse("accounts:espacios")},
        )
        self.assertRedirects(respuesta_leidas, reverse("accounts:espacios"))
        self.assertEqual(
            NotificacionSistema.objects.filter(
                usuario=propietario,
                espacio=espacio,
                leida_en__isnull=True,
            ).count(),
            0,
        )

        self.client.force_login(invitado)
        self.client.post(
            reverse("accounts:seleccionar_espacio"),
            {"espacio_id": espacio.pk},
        )
        self.assertContains(self.client.get(reverse("dashboard")), "Miembro")
        self.assertEqual(
            self.client.get(reverse("finanzas:movimiento_create")).status_code,
            200,
        )

    def test_admin_account_role_badge_is_administrador_in_personal_space(self):
        administrador = self.crear_usuario(
            "administrador-insignia",
            rol=Usuario.Rol.ADMIN,
            is_staff=True,
        )
        self.client.force_login(administrador)
        self.assertContains(self.client.get(reverse("dashboard")), "Administrador")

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
        respuesta_gastos = self.client.get(reverse("gastos:movimiento_list"))
        respuesta_inversiones = self.client.get(reverse("inversiones:inversion_list"))
        respuesta_detalle = self.client.get(
            reverse("inversiones:inversion_detail", args=[inversion.pk])
        )

        self.assertEqual(len(respuesta_movimientos.context["movimientos"]), 0)
        self.assertEqual(len(respuesta_gastos.context["movimientos"]), 0)
        self.assertEqual(len(respuesta_inversiones.context["inversiones"]), 0)
        self.assertEqual(respuesta_detalle.status_code, 404)

    def test_movement_can_be_edited_only_in_the_active_financial_space(self):
        usuario = self.crear_usuario("editar-movimiento")
        externo = self.crear_usuario("externo-edicion")
        espacio = usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        categoria_egreso = Categoria.objects.create(nombre="Gasto original", tipo=Categoria.Tipo.EGRESO)
        categoria_egreso_corregida = Categoria.objects.create(
            nombre="Gasto corregido",
            tipo=Categoria.Tipo.EGRESO,
        )
        categoria_ingreso = Categoria.objects.create(nombre="Ingreso corregido", tipo=Categoria.Tipo.INGRESO)
        movimiento = self.crear_movimiento(usuario, espacio, categoria_egreso, "25.00")
        fecha = timezone.localdate().isoformat()
        url_edicion = reverse("gastos:movimiento_update", args=[movimiento.pk])

        self.client.force_login(usuario)
        respuesta_formulario = self.client.get(url_edicion)
        self.assertEqual(respuesta_formulario.status_code, 200)
        self.assertContains(respuesta_formulario, "Editar gasto")
        self.assertContains(respuesta_formulario, "Guardar cambios")
        self.assertContains(
            self.client.get(reverse("gastos:movimiento_list")),
            reverse("gastos:movimiento_update", args=[movimiento.pk]),
        )
        respuesta = self.client.post(
            url_edicion,
            {
                "categoria": categoria_egreso_corregida.pk,
                "monto": "35.50",
                "descripcion": "Dato corregido",
                "fecha": fecha,
                "usuario": externo.pk,
                "espacio": externo.espacios_financieros.get(
                    tipo=EspacioFinanciero.Tipo.PERSONAL
                ).pk,
                "tipo": Categoria.Tipo.EGRESO,
            },
        )

        self.assertRedirects(respuesta, reverse("gastos:movimiento_list"))
        movimiento.refresh_from_db()
        self.assertEqual(movimiento.categoria, categoria_egreso_corregida)
        self.assertEqual(movimiento.monto, Decimal("35.50"))
        self.assertEqual(movimiento.descripcion, "Dato corregido")
        self.assertEqual(movimiento.tipo, Categoria.Tipo.EGRESO)
        self.assertEqual(movimiento.usuario, usuario)
        self.assertEqual(movimiento.espacio, espacio)

        cliente_sin_cambios = Client()
        cliente_sin_cambios.force_login(usuario)

        cantidad_actividades = ActividadMovimiento.objects.count()
        respuesta_sin_cambios = cliente_sin_cambios.post(
            url_edicion,
            {
                "categoria": categoria_egreso_corregida.pk,
                "monto": "35.50",
                "descripcion": "Dato corregido",
                "fecha": fecha,
            },
        )
        self.assertRedirects(respuesta_sin_cambios, reverse("gastos:movimiento_list"))
        self.assertFalse(list(get_messages(respuesta_sin_cambios.wsgi_request)))
        self.assertEqual(ActividadMovimiento.objects.count(), cantidad_actividades)

        respuesta_categoria_incorrecta = self.client.post(
            url_edicion,
            {
                "categoria": categoria_ingreso.pk,
                "monto": "99.00",
                "descripcion": "No debe cambiar de tipo",
                "fecha": fecha,
            },
        )
        self.assertEqual(respuesta_categoria_incorrecta.status_code, 200)
        movimiento.refresh_from_db()
        self.assertEqual(movimiento.categoria, categoria_egreso_corregida)
        self.assertEqual(movimiento.monto, Decimal("35.50"))

        respuesta_invalida = self.client.post(
            url_edicion,
            {"categoria": "", "monto": "", "descripcion": "", "fecha": ""},
        )
        self.assertEqual(respuesta_invalida.status_code, 200)
        self.assertContains(respuesta_invalida, "No se guardaron los cambios")
        self.assertContains(respuesta_invalida, "Debes seleccionar una categoría.")
        movimiento.refresh_from_db()
        self.assertEqual(movimiento.categoria, categoria_egreso_corregida)
        self.assertEqual(movimiento.monto, Decimal("35.50"))

        self.client.force_login(externo)
        respuesta_ajena = self.client.get(url_edicion)
        self.assertEqual(respuesta_ajena.status_code, 404)

    def test_regular_member_can_delete_and_shared_members_see_who_did_it(self):
        administrador = self.crear_usuario(
            "admin-caja",
            rol=Usuario.Rol.ADMIN,
            is_staff=True,
        )
        familiar = self.crear_usuario("familiar-caja")
        otro_miembro = self.crear_usuario("otro-miembro-caja")
        espacio = EspacioFinanciero.objects.create(
            nombre="Caja compartida",
            tipo=EspacioFinanciero.Tipo.GRUPAL,
            propietario=administrador,
        )
        MembresiaEspacio.objects.create(
            espacio=espacio,
            usuario=administrador,
            es_propietario=True,
            rol=MembresiaEspacio.Rol.ADMINISTRADOR,
        )
        MembresiaEspacio.objects.create(
            espacio=espacio,
            usuario=familiar,
            rol=MembresiaEspacio.Rol.MIEMBRO,
        )
        MembresiaEspacio.objects.create(
            espacio=espacio,
            usuario=otro_miembro,
            rol=MembresiaEspacio.Rol.MIEMBRO,
        )
        categoria = Categoria.objects.create(nombre="Gasto compartido", tipo=Categoria.Tipo.EGRESO)
        movimiento = self.crear_movimiento(administrador, espacio, categoria, "18.00")
        url_eliminacion = reverse("gastos:movimiento_delete", args=[movimiento.pk])

        self.client.force_login(familiar)
        self.client.post(
            reverse("accounts:seleccionar_espacio"),
            {"espacio_id": espacio.pk},
        )
        self.client.post(
            reverse("gastos:movimiento_update", args=[movimiento.pk]),
            {
                "categoria": categoria.pk,
                "monto": "19.00",
                "descripcion": "Actualizado por un miembro",
                "fecha": timezone.localdate().isoformat(),
            },
        )
        self.client.force_login(otro_miembro)
        self.client.post(
            reverse("accounts:seleccionar_espacio"),
            {"espacio_id": espacio.pk},
        )
        respuesta_edicion = self.client.get(reverse("gastos:movimiento_list"))
        self.assertContains(respuesta_edicion, "familiar-caja")
        self.assertContains(respuesta_edicion, "editado")
        self.assertContains(respuesta_edicion, "Actualizado por un miembro")

        self.client.force_login(familiar)
        self.client.post(
            reverse("accounts:seleccionar_espacio"),
            {"espacio_id": espacio.pk},
        )
        respuesta_confirmacion = self.client.get(url_eliminacion)
        self.assertContains(respuesta_confirmacion, "definitivamente")
        self.assertContains(respuesta_confirmacion, "no se podrá recuperar")
        self.assertContains(respuesta_confirmacion, "Cancelar")
        self.assertTrue(Movimiento.objects.filter(pk=movimiento.pk).exists())

        respuesta_familiar = self.client.post(url_eliminacion)
        self.assertRedirects(respuesta_familiar, reverse("gastos:movimiento_list"))
        self.assertFalse(Movimiento.objects.filter(pk=movimiento.pk).exists())

        self.client.force_login(otro_miembro)
        self.client.post(
            reverse("accounts:seleccionar_espacio"),
            {"espacio_id": espacio.pk},
        )
        respuesta_actividad = self.client.get(reverse("gastos:movimiento_list"))
        self.assertContains(respuesta_actividad, "familiar-caja")
        self.assertContains(respuesta_actividad, "editado")
        self.assertContains(respuesta_actividad, "eliminado")
        self.assertContains(respuesta_actividad, "Gasto compartido")

    def test_receipt_download_requires_active_space_membership(self):
        usuario = self.crear_usuario("recibo-propietario")
        externo = self.crear_usuario("recibo-externo")
        espacio = usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        categoria = Categoria.objects.create(nombre="Compra con recibo", tipo=Categoria.Tipo.EGRESO)
        movimiento = self.crear_movimiento(usuario, espacio, categoria, "12.00")
        Movimiento.objects.filter(pk=movimiento.pk).update(recibo="recibos/privado.jpg")
        url_recibo = reverse("gastos:movimiento_receipt", args=[movimiento.pk])

        self.client.force_login(externo)
        respuesta = self.client.get(url_recibo)

        self.assertEqual(respuesta.status_code, 404)

    def test_local_receipts_are_served_through_the_authorized_view(self):
        usuario = self.crear_usuario("recibo-local")
        espacio = usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        categoria = Categoria.objects.create(nombre="Recibo local", tipo=Categoria.Tipo.EGRESO)
        movimiento = self.crear_movimiento(usuario, espacio, categoria, "9.00")
        buffer = BytesIO()
        Image.new("RGB", (4, 4), color="white").save(buffer, format="JPEG")

        self.client.force_login(usuario)
        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root, USE_CLOUDINARY=False):
                movimiento.recibo.save(
                    "recibo.jpg",
                    ContentFile(buffer.getvalue()),
                    save=True,
                )
                respuesta = self.client.get(
                    reverse("gastos:movimiento_receipt", args=[movimiento.pk])
                )
                contenido = b"".join(respuesta.streaming_content)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Content-Type"], "image/jpeg")
        self.assertTrue(contenido.startswith(b"\xff\xd8"))

    @override_settings(USE_CLOUDINARY=True)
    @patch("family_finance.storage.private_download_url", return_value="https://media.example/private")
    def test_cloudinary_receipts_use_temporary_authenticated_delivery(self, private_download_url):
        usuario = self.crear_usuario("recibo-cloudinary")
        espacio = usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        categoria = Categoria.objects.create(nombre="Recibo cloud", tipo=Categoria.Tipo.EGRESO)
        movimiento = self.crear_movimiento(usuario, espacio, categoria, "11.00")
        Movimiento.objects.filter(pk=movimiento.pk).update(recibo="recibos/seguro/recibo")

        self.client.force_login(usuario)
        respuesta = self.client.get(
            reverse("gastos:movimiento_receipt", args=[movimiento.pk])
        )

        self.assertRedirects(
            respuesta,
            "https://media.example/private",
            fetch_redirect_response=False,
        )
        self.assertEqual(private_download_url.call_args.args, ("recibos/seguro/recibo", "jpg"))
        self.assertEqual(private_download_url.call_args.kwargs["type"], "authenticated")
        self.assertGreater(private_download_url.call_args.kwargs["expires_at"], int(timezone.now().timestamp()))

    @override_settings(USE_CLOUDINARY=True)
    @patch("finanzas.management.commands.secure_cloudinary_assets.api.resource")
    @patch("finanzas.management.commands.secure_cloudinary_assets.uploader.rename")
    def test_existing_cloudinary_assets_migrate_only_when_apply_is_requested(
        self,
        rename,
        resource,
    ):
        usuario = self.crear_usuario("recibo-migracion")
        espacio = usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        categoria = Categoria.objects.create(nombre="Recibo migracion", tipo=Categoria.Tipo.EGRESO)
        movimiento = self.crear_movimiento(usuario, espacio, categoria, "13.00")
        Movimiento.objects.filter(pk=movimiento.pk).update(recibo="recibos/antiguos/recibo")
        salida = StringIO()

        call_command("secure_cloudinary_assets", stdout=salida)

        self.assertIn("se encontraron 1 archivos", salida.getvalue())
        resource.assert_not_called()
        rename.assert_not_called()

        resource.return_value = {"type": "upload"}
        call_command("secure_cloudinary_assets", "--apply", stdout=StringIO())

        rename.assert_called_once_with(
            "recibos/antiguos/recibo",
            "recibos/antiguos/recibo",
            type="upload",
            to_type="authenticated",
            resource_type="image",
            invalidate=True,
        )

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
