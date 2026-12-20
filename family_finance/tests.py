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

    def obtener_contexto(self, parametros=None):
        request = RequestFactory().get("/", parametros or {})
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
        evolucion = json.loads(contexto["chart_evolucion_categoria"])

        self.assertEqual(chart["ingresos"][4], 100.0)
        self.assertEqual(chart["egresos"][4], 40.0)
        self.assertNotIn("chart_servicios", contexto)
        self.assertEqual(contexto["tipo_evolucion_dashboard"], Categoria.Tipo.EGRESO)
        self.assertEqual(evolucion["datasets"][0]["label"], "Luz")
        self.assertEqual(evolucion["datasets"][0]["data"][4], 40.0)

    @patch("family_finance.views.timezone.localdate", return_value=date(2026, 12, 12))
    def test_income_category_chart_and_evolution_filter_use_the_active_space(self, _localdate):
        sueldo = Categoria.objects.create(
            nombre="Sueldo",
            tipo=Categoria.Tipo.INGRESO,
            color="#16A34A",
        )
        ingreso_extra = Categoria.objects.create(
            nombre="Ingreso Extra",
            tipo=Categoria.Tipo.INGRESO,
            color="#22C55E",
        )
        ingreso_antiguo = Categoria.objects.create(
            nombre="Ingreso Antiguo",
            tipo=Categoria.Tipo.INGRESO,
        )
        luz = Categoria.objects.create(nombre="Luz", tipo=Categoria.Tipo.EGRESO)
        internet = Categoria.objects.create(nombre="Internet", tipo=Categoria.Tipo.EGRESO)

        movimientos = (
            (sueldo, "40.00", date(2026, 10, 5), self.usuario, self.espacio),
            (sueldo, "100.00", date(2026, 11, 5), self.usuario, self.espacio),
            (ingreso_extra, "25.00", date(2026, 12, 3), self.usuario, self.espacio),
            (ingreso_extra, "10.00", date(2026, 12, 30), self.usuario, self.espacio),
            (ingreso_antiguo, "12.00", date(2026, 6, 30), self.usuario, self.espacio),
            (luz, "60.00", date(2026, 11, 10), self.usuario, self.espacio),
            (internet, "20.00", date(2026, 9, 10), self.usuario, self.espacio),
        )
        for categoria, monto, fecha, usuario, espacio in movimientos:
            Movimiento.objects.create(
                categoria=categoria,
                usuario=usuario,
                espacio=espacio,
                monto=Decimal(monto),
                fecha=fecha,
            )

        otro_usuario = Usuario.objects.create_user(username="otro-familiar", password="test-pass")
        otro_espacio = otro_usuario.espacios_financieros.get(tipo=EspacioFinanciero.Tipo.PERSONAL)
        Movimiento.objects.create(
            categoria=sueldo,
            usuario=otro_usuario,
            espacio=otro_espacio,
            monto=Decimal("500.00"),
            fecha=date(2026, 11, 15),
        )

        contexto_ingresos = self.obtener_contexto({"evolucion_tipo": Categoria.Tipo.INGRESO})
        chart_ingresos = json.loads(contexto_ingresos["chart_ingresos_categoria"])
        evolucion_ingresos = json.loads(contexto_ingresos["chart_evolucion_categoria"])
        indice_noviembre = evolucion_ingresos["labels"].index("Nov 2026")
        indice_octubre = evolucion_ingresos["labels"].index("Oct 2026")
        indice_diciembre = evolucion_ingresos["labels"].index("Dec 2026")

        self.assertEqual(
            chart_ingresos["labels"],
            ["Sueldo", "Ingreso Extra", "Ingreso Antiguo"],
        )
        self.assertEqual(chart_ingresos["datos"], [140.0, 35.0, 12.0])
        self.assertEqual(chart_ingresos["colores"][:2], ["#8B5CF6", "#FACC15"])
        self.assertEqual(
            [serie["label"] for serie in evolucion_ingresos["datasets"]],
            ["Sueldo", "Ingreso Extra"],
        )
        self.assertEqual(evolucion_ingresos["datasets"][0]["data"][indice_octubre], 40.0)
        self.assertEqual(evolucion_ingresos["datasets"][0]["data"][indice_noviembre], 100.0)
        self.assertEqual(evolucion_ingresos["datasets"][1]["data"][indice_diciembre], 35.0)

        contexto_gastos = self.obtener_contexto({"evolucion_tipo": Categoria.Tipo.EGRESO})
        evolucion_gastos = json.loads(contexto_gastos["chart_evolucion_categoria"])
        indice_septiembre = evolucion_gastos["labels"].index("Sep 2026")

        self.assertEqual(
            [serie["label"] for serie in evolucion_gastos["datasets"]],
            ["Luz", "Internet"],
        )
        self.assertEqual(evolucion_gastos["datasets"][0]["data"][indice_noviembre], 60.0)
        self.assertEqual(evolucion_gastos["datasets"][0]["color"], "#FACC15")
        self.assertEqual(evolucion_gastos["datasets"][1]["data"][indice_septiembre], 20.0)

        self.client.force_login(self.usuario)
        respuesta_api = self.client.get(
            reverse("dashboard_evolucion"),
            {"tipo": Categoria.Tipo.INGRESO},
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(respuesta_api.status_code, 200)
        self.assertEqual(respuesta_api.json(), evolucion_ingresos)

        respuesta_api_invalida = self.client.get(
            reverse("dashboard_evolucion"),
            {"tipo": "desconocido"},
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(respuesta_api_invalida.status_code, 400)

        contexto_tipo_invalido = self.obtener_contexto({"evolucion_tipo": "desconocido"})
        self.assertEqual(contexto_tipo_invalido["tipo_evolucion_dashboard"], Categoria.Tipo.EGRESO)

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
        self.assertContains(response, "Ingresos por categoría")
        self.assertContains(response, "Evolución por categoría")
        self.assertContains(response, 'value="INGRESO"')
        self.assertContains(response, 'value="EGRESO"')
