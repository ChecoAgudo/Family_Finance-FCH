import json
from calendar import month_abbr, monthrange
from datetime import date
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from accounts.decorators import rol_requerido
from accounts.models import Usuario
from accounts.space_utils import espacio_actual
from finanzas.models import Categoria, Movimiento
from inversiones.models import Inversion


COLORES_EGRESOS_DASHBOARD = {
    "Agua": "#38BDF8",
    "Gas": "#F97316",
    "Internet": "#818CF8",
    "Luz": "#FACC15",
    "Mercado / Alimentación": "#F59E0B",
    "Otros Gastos": "#94A3B8",
    "Salud": "#F472B6",
    "Transporte": "#A78BFA",
}

COLORES_INGRESOS_DASHBOARD = {
    "Sueldo": "#8B5CF6",
    "Ingreso Extra": "#FACC15",
    "Ganancia de Ventas Online": "#06B6D4",
    "Ganancias de Ventas Colegio": "#F97316",
    "Devolución de Dinero Prestado": "#EC4899",
    "Devolución de Saldo de Gastos": "#3B82F6",
}

PALETA_CATEGORIAS_DASHBOARD = (
    "#14B8A6",
    "#A855F7",
    "#F59E0B",
    "#06B6D4",
    "#EC4899",
    "#84CC16",
    "#6366F1",
    "#FB7185",
    "#0EA5E9",
    "#D946EF",
)


def _ultimos_n_meses(n=6, hoy=None):
    """Devuelve [(año, mes), ...] de los últimos n meses, terminando en el actual."""
    hoy = hoy or timezone.localdate()
    meses = []
    anio, mes = hoy.year, hoy.month
    for _ in range(n):
        meses.append((anio, mes))
        mes -= 1
        if mes == 0:
            mes = 12
            anio -= 1
    return list(reversed(meses))


def _color_categoria_dashboard(tipo, nombre, color):
    colores_tipo = (
        COLORES_INGRESOS_DASHBOARD
        if tipo == Categoria.Tipo.INGRESO
        else COLORES_EGRESOS_DASHBOARD
    )
    if nombre in colores_tipo:
        return colores_tipo[nombre]
    if color and color.upper() != "#4F46E5":
        return color
    indice = sum((posicion + 1) * ord(caracter) for posicion, caracter in enumerate(nombre))
    return PALETA_CATEGORIAS_DASHBOARD[indice % len(PALETA_CATEGORIAS_DASHBOARD)]


def _chart_evolucion_categoria(espacio, tipo, hoy):
    meses = _ultimos_n_meses(6, hoy)
    etiquetas_meses = [f"{month_abbr[mes]} {anio}" for anio, mes in meses]
    inicio_periodo = date(meses[0][0], meses[0][1], 1)
    fin_periodo = date(hoy.year, hoy.month, monthrange(hoy.year, hoy.month)[1])
    indice_mes = {mes: indice for indice, mes in enumerate(meses)}
    series_por_categoria = {}
    movimientos = (
        Movimiento.objects.filter(
            espacio=espacio,
            tipo=tipo,
            fecha__gte=inicio_periodo,
            fecha__lte=fin_periodo,
        )
        .values(
            "categoria_id",
            "categoria__nombre",
            "categoria__color",
            "fecha__year",
            "fecha__month",
        )
        .annotate(total=Sum("monto"))
        .order_by("categoria__nombre", "fecha__year", "fecha__month")
    )
    for movimiento in movimientos:
        categoria_id = movimiento["categoria_id"]
        serie = series_por_categoria.setdefault(
            categoria_id,
            {
                "nombre": movimiento["categoria__nombre"],
                "color_categoria": movimiento["categoria__color"],
                "datos": [Decimal("0.00") for _ in meses],
                "total": Decimal("0.00"),
            },
        )
        total = movimiento["total"]
        indice = indice_mes[(movimiento["fecha__year"], movimiento["fecha__month"])]
        serie["datos"][indice] += total
        serie["total"] += total

    series_evolucion = sorted(
        series_por_categoria.values(),
        key=lambda serie: (-serie["total"], serie["nombre"]),
    )
    return {
        "labels": etiquetas_meses,
        "datasets": [
            {
                "label": serie["nombre"],
                "data": [float(total) for total in serie["datos"]],
                "color": _color_categoria_dashboard(tipo, serie["nombre"], serie["color_categoria"]),
            }
            for serie in series_evolucion
        ],
    }


@login_required
def dashboard(request):
    """
    Panel de control principal (Fase 5): tarjetas resumen y gráficos financieros
    Chart.js, todos calculados a partir de los datos reales ya guardados
    por los módulos de las fases 3 y 4.
    """
    hoy = timezone.localdate()
    anio_iso, semana_iso, _ = hoy.isocalendar()
    espacio = espacio_actual(request)

    saldo_familiar = Movimiento.saldo_familiar(espacio)
    ingresos_semana = (
        Movimiento.objects.filter(
            espacio=espacio,
            tipo=Categoria.Tipo.INGRESO,
            anio=anio_iso,
            semana_iso=semana_iso,
        )
        .aggregate(t=Sum("monto"))["t"]
        or 0
    )
    egresos_semana = (
        Movimiento.objects.filter(
            espacio=espacio,
            tipo=Categoria.Tipo.EGRESO,
            anio=anio_iso,
            semana_iso=semana_iso,
        )
        .aggregate(t=Sum("monto"))["t"]
        or 0
    )
    ganancia_ventas_online = sum(
        inv.ganancia_neta for inv in Inversion.objects.filter(espacio=espacio, activa=True)
    )

    meses = _ultimos_n_meses(6, hoy)
    etiquetas_meses = [f"{month_abbr[m]} {y}" for y, m in meses]

    ingresos_mensuales = [
        float(Movimiento.total_por_tipo(Categoria.Tipo.INGRESO, espacio, anio=y, mes=m))
        for y, m in meses
    ]
    egresos_mensuales = [
        float(Movimiento.total_por_tipo(Categoria.Tipo.EGRESO, espacio, anio=y, mes=m))
        for y, m in meses
    ]

    ingresos_por_categoria = (
        Movimiento.objects.filter(espacio=espacio, tipo=Categoria.Tipo.INGRESO)
        .values("categoria__nombre", "categoria__color")
        .annotate(total=Sum("monto"))
        .order_by("-total", "categoria__nombre")
    )
    gastos_por_categoria = (
        Movimiento.objects.filter(espacio=espacio, tipo=Categoria.Tipo.EGRESO)
        .values("categoria__nombre", "categoria__color")
        .annotate(total=Sum("monto"))
        .order_by("-total", "categoria__nombre")
    )

    tipo_evolucion = request.GET.get("evolucion_tipo", Categoria.Tipo.EGRESO)
    if tipo_evolucion not in Categoria.Tipo.values:
        tipo_evolucion = Categoria.Tipo.EGRESO

    contexto = {
        "saldo_familiar": saldo_familiar,
        "ingresos_semana": ingresos_semana,
        "egresos_semana": egresos_semana,
        "ganancia_ventas_online": ganancia_ventas_online,
        "chart_ingresos_egresos": json.dumps(
            {"labels": etiquetas_meses, "ingresos": ingresos_mensuales, "egresos": egresos_mensuales}
        ),
        "chart_gastos_categoria": json.dumps(
            {
                "labels": [g["categoria__nombre"] for g in gastos_por_categoria],
                "datos": [float(g["total"]) for g in gastos_por_categoria],
                "colores": [
                    _color_categoria_dashboard(
                        Categoria.Tipo.EGRESO,
                        g["categoria__nombre"],
                        g["categoria__color"],
                    )
                    for g in gastos_por_categoria
                ],
            }
        ),
        "chart_ingresos_categoria": json.dumps(
            {
                "labels": [i["categoria__nombre"] for i in ingresos_por_categoria],
                "datos": [float(i["total"]) for i in ingresos_por_categoria],
                "colores": [
                    _color_categoria_dashboard(
                        Categoria.Tipo.INGRESO,
                        i["categoria__nombre"],
                        i["categoria__color"],
                    )
                    for i in ingresos_por_categoria
                ],
            }
        ),
        "chart_evolucion_categoria": json.dumps(
            _chart_evolucion_categoria(espacio, tipo_evolucion, hoy)
        ),
        "tipo_evolucion_dashboard": tipo_evolucion,
        "tipos_evolucion_dashboard": (
            (Categoria.Tipo.INGRESO, "Ingresos"),
            (Categoria.Tipo.EGRESO, "Gastos"),
        ),
    }
    return render(request, "dashboard.html", contexto)


@login_required
@require_GET
def dashboard_evolucion(request):
    tipo = request.GET.get("tipo", Categoria.Tipo.EGRESO)
    if tipo not in Categoria.Tipo.values:
        return JsonResponse({"error": "El tipo de movimiento no es válido."}, status=400)
    return JsonResponse(
        _chart_evolucion_categoria(
            espacio_actual(request),
            tipo,
            timezone.localdate(),
        )
    )


@login_required
def family_admin(request):
    return render(request, "family_admin.html")


@rol_requerido(Usuario.Rol.ADMIN)
def solo_admin_demo(request):
    """
    Vista de prueba: solo un usuario con rol ADMIN puede verla.
    Sirve para verificar en el navegador que un usuario FAMILIAR
    recibe un 403 (Permiso denegado) al intentar entrar aquí.
    """
    return HttpResponse(
        "<h1>Zona exclusiva de Administrador</h1>"
        "<p>Si ves este mensaje, los permisos por rol están funcionando "
        "correctamente.</p>"
        "<a href='/'>Volver al inicio</a>"
    )
