import json
from calendar import month_abbr
from datetime import date

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from accounts.decorators import rol_requerido
from accounts.models import Usuario
from accounts.space_utils import espacio_actual
from finanzas.models import Categoria, Movimiento
from inversiones.models import Inversion
from servicios.models import RegistroServicio, TipoServicio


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


def _ultimos_n_meses(n=6):
    """Devuelve [(año, mes), ...] de los últimos n meses, terminando en el actual."""
    hoy = timezone.localdate()
    meses = []
    anio, mes = hoy.year, hoy.month
    for _ in range(n):
        meses.append((anio, mes))
        mes -= 1
        if mes == 0:
            mes = 12
            anio -= 1
    return list(reversed(meses))


@login_required
def dashboard(request):
    """
    Panel de control principal (Fase 5): tarjetas resumen + 3 gráficos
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

    meses = _ultimos_n_meses(6)
    etiquetas_meses = [f"{month_abbr[m]} {y}" for y, m in meses]

    ingresos_mensuales = [
        float(Movimiento.total_por_tipo(Categoria.Tipo.INGRESO, espacio, anio=y, mes=m))
        for y, m in meses
    ]
    egresos_mensuales = [
        float(Movimiento.total_por_tipo(Categoria.Tipo.EGRESO, espacio, anio=y, mes=m))
        for y, m in meses
    ]

    gastos_por_categoria = (
        Movimiento.objects.filter(espacio=espacio, tipo=Categoria.Tipo.EGRESO)
        .values("categoria__nombre", "categoria__color")
        .annotate(total=Sum("monto"))
        .order_by("-total")
    )

    # Línea de servicios básicos: usa los movimientos cuando no hay un registro mensual dedicado.
    tipos_linea = [t for t in TipoServicio.choices if t[0] != TipoServicio.MERCADO]
    periodos = set(meses)
    registros_servicio = {
        (registro["tipo"], registro["anio"], registro["mes"]): float(registro["monto"])
        for registro in RegistroServicio.objects.filter(
            espacio=espacio,
            anio__in={anio for anio, _ in meses},
            mes__in={mes for _, mes in meses},
        ).values("tipo", "anio", "mes", "monto")
        if (registro["anio"], registro["mes"]) in periodos
    }

    inicio = date(meses[0][0], meses[0][1], 1)
    ultimo_anio, ultimo_mes = meses[-1]
    if ultimo_mes == 12:
        fin_exclusivo = date(ultimo_anio + 1, 1, 1)
    else:
        fin_exclusivo = date(ultimo_anio, ultimo_mes + 1, 1)

    movimientos_servicio = {
        (
            movimiento["categoria__nombre"],
            movimiento["fecha__year"],
            movimiento["fecha__month"],
        ): float(movimiento["total"])
        for movimiento in Movimiento.objects.filter(
            espacio=espacio,
            tipo=Categoria.Tipo.EGRESO,
            categoria__nombre__in=[etiqueta for _, etiqueta in tipos_linea],
            fecha__gte=inicio,
            fecha__lt=fin_exclusivo,
        )
        .values("categoria__nombre", "fecha__year", "fecha__month")
        .annotate(total=Sum("monto"))
    }

    series_servicios = []
    for valor, etiqueta in tipos_linea:
        datos = []
        for y, m in meses:
            monto_registro = registros_servicio.get((valor, y, m))
            monto_movimientos = movimientos_servicio.get((etiqueta, y, m))
            datos.append(monto_registro if monto_registro is not None else monto_movimientos)
        series_servicios.append(
            {
                "etiqueta": etiqueta,
                "datos": datos,
                "color": COLORES_EGRESOS_DASHBOARD.get(etiqueta),
            }
        )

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
                    COLORES_EGRESOS_DASHBOARD.get(g["categoria__nombre"], g["categoria__color"])
                    for g in gastos_por_categoria
                ],
            }
        ),
        "chart_servicios": json.dumps({"labels": etiquetas_meses, "series": series_servicios}),
    }
    return render(request, "dashboard.html", contexto)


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
