from django.core.management.base import BaseCommand

from finanzas.models import Categoria

CATEGORIAS_INICIALES = [
    # (nombre, tipo, icono, color)
    ("Sueldo", Categoria.Tipo.INGRESO, "briefcase", "#16A34A"),
    ("Ingreso Extra", Categoria.Tipo.INGRESO, "plus-circle", "#22C55E"),
    ("Ganancia de Ventas Online", Categoria.Tipo.INGRESO, "trending-up", "#0EA5E9"),
    ("Ganancias de Ventas Colegio", Categoria.Tipo.INGRESO, "school", "#0EA5E9"),
    ("Devolución de Dinero Prestado", Categoria.Tipo.INGRESO, "corner-up-left", "#16A34A"),
    ("Devolución de Saldo de Gastos", Categoria.Tipo.INGRESO, "rotate-ccw", "#22C55E"),
    ("Mercado / Alimentación", Categoria.Tipo.EGRESO, "shopping-cart", "#F97316"),
    ("Luz", Categoria.Tipo.EGRESO, "zap", "#EAB308"),
    ("Agua", Categoria.Tipo.EGRESO, "droplet", "#3B82F6"),
    ("Gas", Categoria.Tipo.EGRESO, "flame", "#EF4444"),
    ("Internet", Categoria.Tipo.EGRESO, "wifi", "#8B5CF6"),
    ("Transporte", Categoria.Tipo.EGRESO, "bus", "#64748B"),
    ("Salud", Categoria.Tipo.EGRESO, "heart-pulse", "#DB2777"),
    ("Otros Gastos", Categoria.Tipo.EGRESO, "more-horizontal", "#78716C"),
    ("Préstamo", Categoria.Tipo.EGRESO, "hand-coins", "#DC2626"),
    ("Construcción", Categoria.Tipo.EGRESO, "construction", "#EA580C"),
    ("Electrodoméstico", Categoria.Tipo.EGRESO, "plug", "#D97706"),
    ("Capital", Categoria.Tipo.EGRESO, "landmark", "#B91C1C"),
    ("Alquiler", Categoria.Tipo.EGRESO, "house", "#C2410C"),
    ("Educación", Categoria.Tipo.EGRESO, "book-open", "#7C3AED"),
    ("Viáticos/Viaje", Categoria.Tipo.EGRESO, "plane", "#2563EB"),
    ("Inmuebles/Muebles", Categoria.Tipo.EGRESO, "armchair", "#9333EA"),
    ("Impuestos", Categoria.Tipo.EGRESO, "receipt", "#BE123C"),
    ("Depósito", Categoria.Tipo.EGRESO, "building", "#475569"),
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
