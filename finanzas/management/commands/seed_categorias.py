from django.core.management.base import BaseCommand

from finanzas.models import Categoria

CATEGORIAS_INICIALES = [
    # (nombre, tipo, icono, color)
    ("Sueldo", Categoria.Tipo.INGRESO, "briefcase", "#16A34A"),
    ("Ingreso Extra", Categoria.Tipo.INGRESO, "plus-circle", "#22C55E"),
    ("Ganancia de Ventas Online", Categoria.Tipo.INGRESO, "trending-up", "#0EA5E9"),
    ("Mercado / Alimentación", Categoria.Tipo.EGRESO, "shopping-cart", "#F97316"),
    ("Luz", Categoria.Tipo.EGRESO, "zap", "#EAB308"),
    ("Agua", Categoria.Tipo.EGRESO, "droplet", "#3B82F6"),
    ("Gas", Categoria.Tipo.EGRESO, "flame", "#EF4444"),
    ("Internet", Categoria.Tipo.EGRESO, "wifi", "#8B5CF6"),
    ("Transporte", Categoria.Tipo.EGRESO, "bus", "#64748B"),
    ("Salud", Categoria.Tipo.EGRESO, "heart-pulse", "#DB2777"),
    ("Otros Gastos", Categoria.Tipo.EGRESO, "more-horizontal", "#78716C"),
]


class Command(BaseCommand):
    help = "Crea las categorías de ingreso/egreso iniciales si todavía no existen."

    def handle(self, *args, **options):
        creadas = 0
        for nombre, tipo, icono, color in CATEGORIAS_INICIALES:
            _, fue_creada = Categoria.objects.get_or_create(
                nombre=nombre, defaults={"tipo": tipo, "icono": icono, "color": color}
            )
            creadas += int(fue_creada)
        self.stdout.write(self.style.SUCCESS(f"Categorías listas. Se crearon {creadas} nuevas."))
