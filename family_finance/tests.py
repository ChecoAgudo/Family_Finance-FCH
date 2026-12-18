import json
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.models import EspacioFinanciero, Usuario
from finanzas.models import Categoria, Movimiento
from family_finance.views import dashboard
from servicios.models import RegistroServicio, TipoServicio


class DashboardServiciosTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(username="familiar", password="test-pass")
        self.espacio = self.usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)

    def obtener_contexto(self):
        request = RequestFactory().get("/")
        request.user = self.usuario
        request.session = {}
        with patch("family_finance.views.render", side_effect=lambda _request, _template, context: context):
            return dashboard(request)

    def obtener_series(self):
        return json.loads(self.obtener_contexto()["chart_servicios"])["series"]

    @patch("family_finance.views.timezone.localdate", return_value=date(2026, 12, 12))
    def test_chart_uses_monthly_expense_movements_when_no_service_record_exists(self, _localdate):
        luz = Categoria.objects.create(nombre="Luz", tipo=Categoria.Tipo.EGRESO)
        internet = Categoria.objects.create(nombre="Internet", tipo=Categoria.Tipo.EGRESO)
        Movimiento.objects.create(
            categoria=luz,
            usuario=self.usuario,
            espacio=self.espacio,
            monto=Decimal("50.00"),
            fecha=date(2026, 11, 5),
        )
        Movimiento.objects.create(
            categoria=luz,
            usuario=self.usuario,
            espacio=self.espacio,
            monto=Decimal("25.00"),
            fecha=date(2026, 11, 20),
        )
        Movimiento.objects.create(
            categoria=internet,
            usuario=self.usuario,
            espacio=self.espacio,
            monto=Decimal("80.00"),
            fecha=date(2026, 10, 10),
        )

        series = self.obtener_series()
        por_tipo = {item["etiqueta"]: item["datos"] for item in series}

        self.assertEqual(por_tipo["Luz"][4], 75.0)
        self.assertEqual(por_tipo["Internet"][3], 80.0)
        self.assertIsNone(por_tipo["Agua"][4])

    @patch("family_finance.views.timezone.localdate", return_value=date(2026, 12, 12))
    def test_monthly_service_record_takes_precedence_over_expense_movements(self, _localdate):
        luz = Categoria.objects.create(nombre="Luz", tipo=Categoria.Tipo.EGRESO)
        RegistroServicio.objects.create(
            tipo=TipoServicio.LUZ,
            espacio=self.espacio,
            monto=Decimal("100.00"),
            mes=11,
            anio=2026,
        )
        Movimiento.objects.create(
            categoria=luz,
            usuario=self.usuario,
            espacio=self.espacio,
            monto=Decimal("50.00"),
            fecha=date(2026, 11, 5),
        )

        series = self.obtener_series()
        luz_serie = next(item for item in series if item["etiqueta"] == "Luz")

        self.assertEqual(luz_serie["datos"][4], 100.0)

    def test_dashboard_charts_use_the_expense_palette(self):
        colores_esperados = {
            "Agua": "#38BDF8",
            "Gas": "#F97316",
            "Internet": "#818CF8",
            "Luz": "#FACC15",
            "Mercado / Alimentación": "#F59E0B",
            "Otros Gastos": "#94A3B8",
            "Salud": "#F472B6",
            "Transporte": "#A78BFA",
        }
        for nombre in colores_esperados:
            categoria = Categoria.objects.create(nombre=nombre, tipo=Categoria.Tipo.EGRESO)
            Movimiento.objects.create(
                categoria=categoria,
                usuario=self.usuario,
                espacio=self.espacio,
                monto=Decimal("45.00"),
            )

        contexto = self.obtener_contexto()
        series_servicios = json.loads(contexto["chart_servicios"])["series"]
        gastos_por_categoria = json.loads(contexto["chart_gastos_categoria"])
        colores_gastos = dict(zip(gastos_por_categoria["labels"], gastos_por_categoria["colores"]))
        colores_servicios = {item["etiqueta"]: item["color"] for item in series_servicios}

        self.assertEqual(colores_gastos, colores_esperados)
        self.assertEqual(
            {nombre: colores_servicios[nombre] for nombre in ("Agua", "Gas", "Internet", "Luz")},
            {nombre: colores_esperados[nombre] for nombre in ("Agua", "Gas", "Internet", "Luz")},
        )

    def test_dashboard_formats_currency_with_two_decimal_places(self):
        ingreso = Categoria.objects.create(nombre="Ingreso prueba", tipo=Categoria.Tipo.INGRESO)
        egreso = Categoria.objects.create(nombre="Egreso prueba", tipo=Categoria.Tipo.EGRESO)
        Movimiento.objects.create(
            categoria=ingreso,
            usuario=self.usuario,
            espacio=self.espacio,
            monto=Decimal("18.40"),
        )
        Movimiento.objects.create(
            categoria=egreso,
            usuario=self.usuario,
            espacio=self.espacio,
            monto=Decimal("3.10"),
        )
        self.client.force_login(self.usuario)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200, response.content.decode())
        rendered = response.content.decode()
        self.assertRegex(rendered, r"Bs\.\s*15[,.]30")
        self.assertNotRegex(rendered, r"Bs\.\s*15[,.]300000")
