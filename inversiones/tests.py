from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import EspacioFinanciero, Usuario

from .forms import VentaForm
from .models import GastoOperativo, Inversion, Venta


class InversionesTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="inversionista",
            password="Clave-segura-123",
        )
        self.espacio = EspacioFinanciero.objects.get(
            propietario=self.usuario,
            tipo=EspacioFinanciero.Tipo.PERSONAL,
        )
        self.inversion = Inversion.objects.create(
            nombre="Lote de paraguas",
            descripcion="Paraguas plegables",
            capital_invertido=Decimal("1700.00"),
            cantidad_adquirida=80,
            fecha_compra=date(2026, 12, 1),
            responsable=self.usuario,
            espacio=self.espacio,
        )
        self.client.force_login(self.usuario)

    def test_detail_shows_inventory_and_explains_both_record_forms(self):
        response = self.client.get(
            reverse("inversiones:inversion_detail", args=[self.inversion.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unidades compradas")
        self.assertContains(response, "Unidades disponibles")
        self.assertContains(response, "Concepto del gasto")
        self.assertContains(response, "Precio por unidad (Bs.)")
        self.assertContains(response, "Persona que realizó la venta o entrega")

    def test_sale_total_and_stock_are_calculated_from_unit_price_and_quantity(self):
        form = VentaForm(
            data={
                "vendedor": "Ana Pérez",
                "cliente": "Cliente 1",
                "precio_unitario": "25.50",
                "cantidad": "2",
                "fecha": "2026-12-29",
            },
            inversion=self.inversion,
        )

        self.assertTrue(form.is_valid(), form.errors)
        form.instance.inversion = self.inversion
        venta = form.save()

        self.assertEqual(venta.monto, Decimal("51.00"))
        self.assertEqual(venta.vendedor, "Ana Pérez")
        self.assertEqual(self.inversion.unidades_disponibles, 78)

    def test_sale_endpoint_saves_seller_and_computed_total(self):
        response = self.client.post(
            reverse("inversiones:venta_create", args=[self.inversion.pk]),
            {
                "vendedor": "Ana Pérez",
                "cliente": "Cliente 1",
                "precio_unitario": "25.50",
                "cantidad": "2",
                "fecha": "2026-12-29",
            },
        )

        self.assertRedirects(
            response,
            reverse("inversiones:inversion_detail", args=[self.inversion.pk]),
        )
        venta = Venta.objects.get(inversion=self.inversion)
        self.assertEqual(venta.vendedor, "Ana Pérez")
        self.assertEqual(venta.monto, Decimal("51.00"))
        self.assertEqual(self.inversion.unidades_disponibles, 78)

    def test_operating_expense_endpoint_still_saves_expense(self):
        response = self.client.post(
            reverse("inversiones:gasto_create", args=[self.inversion.pk]),
            {
                "concepto": "Envío del lote",
                "monto": "25.00",
                "fecha": "2026-12-29",
            },
        )

        self.assertRedirects(
            response,
            reverse("inversiones:inversion_detail", args=[self.inversion.pk]),
        )
        gasto = GastoOperativo.objects.get(inversion=self.inversion)
        self.assertEqual(gasto.concepto, "Envío del lote")
        self.assertEqual(gasto.monto, Decimal("25.00"))

    def test_sale_form_rejects_quantity_above_available_stock(self):
        Venta.objects.create(
            inversion=self.inversion,
            vendedor="Ana Pérez",
            precio_unitario=Decimal("25.50"),
            monto=Decimal("25.50"),
            cantidad=79,
            fecha=date(2026, 12, 29),
        )
        form = VentaForm(
            data={
                "vendedor": "Luis Ruiz",
                "precio_unitario": "26.00",
                "cantidad": "2",
                "fecha": "2026-12-30",
            },
            inversion=self.inversion,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("Solo quedan 1 unidades disponibles", str(form.errors))

    def test_sale_endpoint_does_not_save_more_units_than_stock(self):
        response = self.client.post(
            reverse("inversiones:venta_create", args=[self.inversion.pk]),
            {
                "vendedor": "Luis Ruiz",
                "precio_unitario": "25.50",
                "cantidad": "81",
                "fecha": "2026-12-29",
            },
            follow=True,
        )

        self.assertRedirects(
            response,
            reverse("inversiones:inversion_detail", args=[self.inversion.pk]),
        )
        self.assertFalse(Venta.objects.filter(inversion=self.inversion).exists())
        self.assertContains(response, "Solo quedan 80 unidades disponibles")

    def test_existing_lot_can_be_updated_to_start_inventory_tracking(self):
        self.inversion.cantidad_adquirida = None
        self.inversion.save(update_fields=["cantidad_adquirida"])

        response = self.client.post(
            reverse("inversiones:inversion_update", args=[self.inversion.pk]),
            {
                "nombre": self.inversion.nombre,
                "descripcion": self.inversion.descripcion,
                "capital_invertido": "1700.00",
                "cantidad_adquirida": "80",
                "fecha_compra": "2026-12-01",
            },
        )

        self.assertRedirects(
            response,
            reverse("inversiones:inversion_detail", args=[self.inversion.pk]),
        )
        self.inversion.refresh_from_db()
        self.assertEqual(self.inversion.cantidad_adquirida, 80)
