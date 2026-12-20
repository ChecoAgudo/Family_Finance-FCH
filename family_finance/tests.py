import json
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.models import EspacioFinanciero, Usuario
from finanzas.models import Categoria, Movimiento
from family_finance.views import dashboard


class DashboardFinanceChartsTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(username="familiar", password="test-pass")
        self.espacio = self.usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)

    def obtener_contexto(self):
        request = RequestFactory().get("/")
        request.user = self.usuario
        request.session = {}
        with patch("family_finance.views.render", side_effect=lambda _request, _template, context: context):
            return dashboard(request)

    @patch("family_finance.views.timezone.localdate", return_value=date(2026, 12, 12))
    def test_dashboard_monthly_income_and_expenses_use_their_own_movements(self, _localdate):
        ingreso = Categoria.objects.create(nombre="Sueldo", tipo=Categoria.Tipo.INGRESO)
        egreso = Categoria.objects.create(nombre="Luz", tipo=Categoria.Tipo.EGRESO)
        Movimiento.objects.create(
            categoria=ingreso,
            usuario=self.usuario,
            espacio=self.espacio,
            monto=Decimal("100.00"),
            fecha=date(2026, 11, 5),
        )
        Movimiento.objects.create(
            categoria=egreso,
            usuario=self.usuario,
            espacio=self.espacio,
            monto=Decimal("40.00"),
            fecha=date(2026, 11, 10),
        )

        contexto = self.obtener_contexto()
        chart = json.loads(contexto["chart_ingresos_egresos"])

        self.assertEqual(chart["ingresos"][4], 100.0)
        self.assertEqual(chart["egresos"][4], 40.0)
        self.assertNotIn("chart_servicios", contexto)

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
        gastos_por_categoria = json.loads(contexto["chart_gastos_categoria"])
        colores_gastos = dict(zip(gastos_por_categoria["labels"], gastos_por_categoria["colores"]))

        self.assertEqual(colores_gastos, colores_esperados)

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
