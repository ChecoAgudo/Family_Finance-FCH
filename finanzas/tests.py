import io
import tempfile
import zipfile
from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import EspacioFinanciero, Usuario
from finanzas.models import Categoria, Movimiento


def crear_docx():
    contenido = io.BytesIO()
    with zipfile.ZipFile(contenido, "w") as docx:
        docx.writestr("[Content_Types].xml", "<Types/>")
        docx.writestr("word/document.xml", "<document/>")
    return contenido.getvalue()


class MovimientoModuleSeparationTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(username="separacion-user", password="test-pass")
        self.espacio = self.usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        self.categoria_ingreso = Categoria.objects.create(
            nombre="Ingreso de prueba",
            tipo=Categoria.Tipo.INGRESO,
        )
        self.categoria_egreso = Categoria.objects.create(
            nombre="Gasto de prueba",
            tipo=Categoria.Tipo.EGRESO,
        )
        self.client.force_login(self.usuario)

    def crear_movimiento(self, categoria, monto):
        return Movimiento.objects.create(
            categoria=categoria,
            usuario=self.usuario,
            espacio=self.espacio,
            monto=Decimal(monto),
            fecha=date.today(),
        )

    def test_income_and_expense_pages_show_only_their_own_movements(self):
        ingreso = self.crear_movimiento(self.categoria_ingreso, "25.00")
        egreso = self.crear_movimiento(self.categoria_egreso, "10.00")

        respuesta_ingresos = self.client.get(reverse("finanzas:movimiento_list"))
        respuesta_gastos = self.client.get(reverse("gastos:movimiento_list"))

        self.assertEqual(
            [movimiento.pk for movimiento in respuesta_ingresos.context["movimientos"]],
            [ingreso.pk],
        )
        self.assertEqual(
            [movimiento.pk for movimiento in respuesta_gastos.context["movimientos"]],
            [egreso.pk],
        )
        self.assertContains(respuesta_ingresos, "Ingresos")
        self.assertContains(respuesta_gastos, "Gastos")
        self.assertContains(respuesta_ingresos, "metric-positive")
        self.assertContains(respuesta_gastos, "metric-negative")

    def test_create_routes_reject_categories_from_the_other_type(self):
        fecha = date.today().isoformat()
        datos = {
            "monto": "15.00",
            "descripcion": "Prueba de tipo",
            "fecha": fecha,
        }

        respuesta_ingreso_invalido = self.client.post(
            reverse("finanzas:movimiento_create"),
            {**datos, "categoria": self.categoria_egreso.pk},
        )
        self.assertEqual(respuesta_ingreso_invalido.status_code, 200)
        self.assertFalse(Movimiento.objects.exists())

        respuesta_ingreso = self.client.post(
            reverse("finanzas:movimiento_create"),
            {**datos, "categoria": self.categoria_ingreso.pk},
        )
        self.assertRedirects(respuesta_ingreso, reverse("finanzas:movimiento_list"))

        respuesta_gasto = self.client.post(
            reverse("gastos:movimiento_create"),
            {**datos, "categoria": self.categoria_egreso.pk},
        )
        self.assertRedirects(respuesta_gasto, reverse("gastos:movimiento_list"))
        self.assertEqual(
            list(Movimiento.objects.order_by("tipo").values_list("tipo", flat=True)),
            [Categoria.Tipo.EGRESO, Categoria.Tipo.INGRESO],
        )

    def test_update_delete_and_receipt_routes_cannot_cross_movement_types(self):
        ingreso = self.crear_movimiento(self.categoria_ingreso, "25.00")
        egreso = self.crear_movimiento(self.categoria_egreso, "10.00")

        urls_ajenas = (
            reverse("finanzas:movimiento_update", args=[egreso.pk]),
            reverse("finanzas:movimiento_delete", args=[egreso.pk]),
            reverse("finanzas:movimiento_receipt", args=[egreso.pk]),
            reverse("gastos:movimiento_update", args=[ingreso.pk]),
            reverse("gastos:movimiento_delete", args=[ingreso.pk]),
            reverse("gastos:movimiento_receipt", args=[ingreso.pk]),
        )

        for url in urls_ajenas:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)


class MovimientoComprobanteTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(username="caja-user", password="test-pass")
        self.espacio = self.usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        self.categoria = Categoria.objects.create(
            nombre="Comprobantes",
            tipo=Categoria.Tipo.EGRESO,
        )
        self.client.force_login(self.usuario)

    def crear_movimiento(self, archivo, monto="12.30"):
        respuesta = self.client.post(
            reverse("gastos:movimiento_create"),
            {
                "categoria": self.categoria.pk,
                "monto": monto,
                "descripcion": "",
                "fecha": date.today().isoformat(),
                "recibo": archivo,
            },
        )
        self.assertEqual(respuesta.status_code, 302, respuesta.content.decode())
        return Movimiento.objects.latest("pk")

    @override_settings(USE_CLOUDINARY=False)
    def test_accepts_supported_documents_and_serves_them_with_correct_content_type(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                casos = (
                    ("factura.pdf", b"%PDF-1.4 comprobante", "application/pdf", False),
                    ("nota.txt", b"Comprobante de prueba", "text/plain", False),
                    (
                        "documento.docx",
                        crear_docx(),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        True,
                    ),
                )
                for indice, (nombre, contenido, tipo, adjunto) in enumerate(casos):
                    movimiento = self.crear_movimiento(
                        SimpleUploadedFile(nombre, contenido),
                        monto=f"{indice + 1}.30",
                    )

                    respuesta = self.client.get(
                        reverse("gastos:movimiento_receipt", args=[movimiento.pk])
                    )

                    self.assertEqual(respuesta.status_code, 200)
                    self.assertEqual(respuesta["Content-Type"], tipo)
                    self.assertEqual(
                        respuesta["Content-Disposition"].startswith("attachment;"),
                        adjunto,
                    )
                    self.assertEqual(b"".join(respuesta.streaming_content), contenido)
                    self.assertFalse(movimiento.recibo_es_imagen)

    @override_settings(USE_CLOUDINARY=False)
    def test_images_are_still_accepted_and_compressed(self):
        imagen = Image.new("RGB", (4, 4), "red")
        contenido = io.BytesIO()
        imagen.save(contenido, format="PNG")

        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                movimiento = self.crear_movimiento(
                    SimpleUploadedFile("recibo.png", contenido.getvalue())
                )

        self.assertTrue(movimiento.recibo_es_imagen)
        self.assertTrue(movimiento.recibo.name.endswith(".jpg"))

    def test_rejects_files_that_do_not_match_their_extension(self):
        respuesta = self.client.post(
            reverse("gastos:movimiento_create"),
            {
                "categoria": self.categoria.pk,
                "monto": "12.30",
                "descripcion": "",
                "fecha": date.today().isoformat(),
                "recibo": SimpleUploadedFile("factura.pdf", b"not a PDF"),
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("El archivo no parece ser un PDF válido.", respuesta.content.decode())
        self.assertFalse(Movimiento.objects.exists())
