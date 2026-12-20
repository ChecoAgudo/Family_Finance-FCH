from django.db import migrations


CATEGORIAS = (
    ("Ganancias de Ventas Colegio", "INGRESO", "school", "#0EA5E9"),
    ("Devolución de Dinero Prestado", "INGRESO", "corner-up-left", "#16A34A"),
    ("Devolución de Saldo de Gastos", "INGRESO", "rotate-ccw", "#22C55E"),
    ("Préstamo", "EGRESO", "hand-coins", "#DC2626"),
    ("Construcción", "EGRESO", "construction", "#EA580C"),
    ("Electrodoméstico", "EGRESO", "plug", "#D97706"),
    ("Capital", "EGRESO", "landmark", "#B91C1C"),
    ("Alquiler", "EGRESO", "house", "#C2410C"),
    ("Educación", "EGRESO", "book-open", "#7C3AED"),
    ("Viáticos/Viaje", "EGRESO", "plane", "#2563EB"),
    ("Inmuebles/Muebles", "EGRESO", "armchair", "#9333EA"),
    ("Impuestos", "EGRESO", "receipt", "#BE123C"),
    ("Depósito", "EGRESO", "building", "#475569"),
)


def crear_categorias(apps, schema_editor):
    Categoria = apps.get_model("finanzas", "Categoria")
    for nombre, tipo, icono, color in CATEGORIAS:
        Categoria.objects.get_or_create(
            nombre=nombre,
            defaults={
                "tipo": tipo,
                "icono": icono,
                "color": color,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("finanzas", "0004_alter_movimiento_recibo"),
    ]

    operations = [
        migrations.RunPython(crear_categorias, migrations.RunPython.noop),
    ]
