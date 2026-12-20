import io
import tempfile
import zipfile
from datetime import date
from decimal import Decimal
from unittest.mock import patch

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
        self.assertEqual(respuesta_ingresos.context["total_movimientos"], Decimal("25.00"))
        self.assertEqual(respuesta_gastos.context["total_movimientos"], Decimal("10.00"))
        self.assertContains(respuesta_ingresos, "Ingresos")
        self.assertContains(respuesta_gastos, "Gastos")
        self.assertContains(respuesta_ingresos, "total-income")
        self.assertContains(respuesta_gastos, "total-expense")
        self.assertContains(respuesta_ingresos, "metric-positive")
        self.assertContains(respuesta_gastos, "metric-negative")
        self.assertContains(respuesta_ingresos, "period-filter--income")
        self.assertContains(respuesta_gastos, "period-filter--expense")
        self.assertContains(respuesta_ingresos, "Esta Semana")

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

    @patch("finanzas.views.timezone.localdate", return_value=date(2026, 3, 11))
    def test_category_and_period_filters_also_limit_the_total(self, _localdate):
        otra_categoria = Categoria.objects.create(
            nombre="Otro ingreso",
            tipo=Categoria.Tipo.INGRESO,
        )
        otro_gasto = Categoria.objects.create(
            nombre="Otro gasto",
            tipo=Categoria.Tipo.EGRESO,
        )
        movimientos = (
            (self.categoria_ingreso, "10.00", date(2026, 3, 9)),
            (self.categoria_ingreso, "5.00", date(2026, 3, 15)),
            (self.categoria_ingreso, "2.00", date(2026, 3, 10)),
            (self.categoria_ingreso, "20.00", date(2026, 4, 2)),
            (self.categoria_ingreso, "30.00", date(2025, 3, 2)),
            (otra_categoria, "7.00", date(2026, 3, 10)),
            (self.categoria_egreso, "100.00", date(2026, 3, 10)),
            (otro_gasto, "25.00", date(2026, 3, 10)),
        )
        for categoria, monto, fecha in movimientos:
            Movimiento.objects.create(
                categoria=categoria,
                usuario=self.usuario,
                espacio=self.espacio,
                monto=Decimal(monto),
                fecha=fecha,
            )

        url = reverse("finanzas:movimiento_list")
        respuesta_categoria = self.client.get(
            url,
            {"categoria": self.categoria_ingreso.pk},
        )
        self.assertEqual(respuesta_categoria.context["total_movimientos"], Decimal("67.00"))

        filtros = (
            ({"categoria": self.categoria_ingreso.pk, "periodo": "anual"}, "37.00"),
            (
                {
                    "categoria": self.categoria_ingreso.pk,
                    "periodo": "mensual",
                },
                "17.00",
            ),
            (
                {
                    "categoria": self.categoria_ingreso.pk,
                    "periodo": "semanal",
                },
                "17.00",
            ),
            (
                {
                    "categoria": self.categoria_ingreso.pk,
                    "periodo": "personalizado",
                    "desde": "2026-03-09",
                    "hasta": "2026-03-10",
                },
                "12.00",
            ),
        )
        for parametros, total_esperado in filtros:
            with self.subTest(parametros=parametros):
                respuesta = self.client.get(url, parametros)
                self.assertEqual(
                    respuesta.context["total_movimientos"],
                    Decimal(total_esperado),
                )
                self.assertTrue(
                    all(
                        movimiento.categoria_id == self.categoria_ingreso.pk
                        for movimiento in respuesta.context["movimientos"]
                    )
                )

        respuesta_rango = self.client.get(
            url,
            {
                "categoria": self.categoria_ingreso.pk,
                "periodo": "personalizado",
                "desde": "2026-03-09",
                "hasta": "2026-03-10",
            },
        )
        url_categoria = next(
            filtro["url"]
            for filtro in respuesta_rango.context["filtros_categoria"]
            if filtro["etiqueta"] == otra_categoria.nombre
        )
        self.assertIn("periodo=personalizado", url_categoria)
        self.assertIn("desde=2026-03-09", url_categoria)
        self.assertIn("hasta=2026-03-10", url_categoria)

        respuesta_gastos = self.client.get(
            reverse("gastos:movimiento_list"),
            {
                "categoria": self.categoria_egreso.pk,
                "periodo": "anual",
            },
        )
        self.assertEqual(respuesta_gastos.context["total_movimientos"], Decimal("100.00"))
        self.assertEqual(len(respuesta_gastos.context["movimientos"]), 1)

    def test_invalid_filters_show_errors_without_presenting_an_unfiltered_total(self):
        self.crear_movimiento(self.categoria_ingreso, "25.00")

        respuesta = self.client.get(
            reverse("finanzas:movimiento_list"),
            {
                "periodo": "personalizado",
                "desde": "2026-03-10",
                "hasta": "2026-03-09",
            },
        )

        self.assertIsNone(respuesta.context["total_movimientos"])
        self.assertEqual(len(respuesta.context["movimientos"]), 0)
        self.assertContains(respuesta, "posterior al inicio")
        self.assertContains(respuesta, "No se pudo aplicar el filtro")

        respuesta_incompleta = self.client.get(
            reverse("finanzas:movimiento_list"),
            {"periodo": "personalizado", "desde": "2026-03-09"},
        )
        self.assertIsNone(respuesta_incompleta.context["total_movimientos"])
        self.assertContains(respuesta_incompleta, "Indica la fecha de fin")

    def test_requested_categories_are_available_in_the_correct_create_forms(self):
        ingresos = (
            "Ganancias de Ventas Colegio",
            "Devolución de Dinero Prestado",
            "Devolución de Saldo de Gastos",
        )
        gastos = (
            "Préstamo",
            "Construcción",
            "Electrodoméstico",
            "Capital",
            "Alquiler",
            "Educación",
            "Viáticos/Viaje",
            "Inmuebles/Muebles",
            "Impuestos",
            "Depósito",
        )

        for url_name, categorias, tipo in (
            ("finanzas:movimiento_create", ingresos, Categoria.Tipo.INGRESO),
            ("gastos:movimiento_create", gastos, Categoria.Tipo.EGRESO),
        ):
            respuesta = self.client.get(reverse(url_name))
            self.assertEqual(respuesta.status_code, 200)
            for nombre in categorias:
                with self.subTest(nombre=nombre):
                    categoria = Categoria.objects.get(nombre=nombre)
                    self.assertEqual(categoria.tipo, tipo)
                    self.assertContains(respuesta, nombre)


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
