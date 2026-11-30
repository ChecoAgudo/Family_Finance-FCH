# Sistema Web de Administración Financiera Familiar e Inversiones

## Fase 1 — Estructura, settings, modelos y seeds

### Árbol de directorios entregado en esta fase

```
family_finance/
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── family_finance/              # Configuración del proyecto
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── accounts/                     # Usuarios y roles (Admin / Familiar)
│   ├── __init__.py
│   ├── apps.py
│   ├── models.py
│   ├── admin.py
│   └── management/commands/seed_roles.py
├── finanzas/                     # Flujo de caja: categorías, ingresos/egresos, recibos
│   ├── __init__.py
│   ├── apps.py
│   ├── models.py
│   ├── admin.py
│   └── management/commands/seed_categorias.py
├── servicios/                    # Servicios básicos del hogar + motor de promedios
│   ├── __init__.py
│   ├── apps.py
│   ├── models.py
│   └── admin.py
├── inversiones/                  # Inversiones y ventas online: ROI, ganancia neta
│   ├── __init__.py
│   ├── apps.py
│   ├── models.py
│   └── admin.py
├── templates/                    # Para Fase 3
├── static/                       # Para Fase 3
└── media/
    └── recibos/
```

### Comandos exactos para inicializar el proyecto

```bash
# 1. Crear y activar entorno virtual
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Variables de entorno
cp .env.example .env            # luego edita SECRET_KEY, etc.

# 4. Migraciones (SQLite por defecto)
python manage.py makemigrations accounts finanzas servicios inversiones
python manage.py migrate

# 5. Datos iniciales (rol Admin + categorías)
python manage.py seed_roles
python manage.py seed_categorias

# 6. Superusuario para /admin/ (opcional si ya tienes el de seed_roles)
python manage.py createsuperuser

# 7. Levantar el servidor (accesible desde el Wi-Fi de casa en la Fase 5)
python manage.py runserver 0.0.0.0:8000
```

### Decisiones clave de esta fase

- **Usuario personalizado (`accounts.Usuario`)** con campo `rol` (`ADMIN` / `FAMILIAR`) en vez de usar grupos de Django,
  porque los permisos requeridos (eliminar registros, ver reportes completos) son binarios y específicos del dominio.
- **`Decimal` en todos los montos** (nunca `float`), tal como pide la consigna, para evitar errores de redondeo en dinero.
- **Semana/año ISO calculados automáticamente** (`Movimiento.semana_iso`, `.anio`) en el `save()`, para que el
  "Saldo Disponible" semanal (Fase 2/5) se pueda agregar con un simple `filter(anio=..., semana_iso=...)`.
- **Promedios de servicios básicos** resueltos con un `classmethod` (`RegistroServicio.promedio_mensual`) parametrizado
  por número de meses (3/6/12), reutilizable desde el admin, las vistas y el futuro dashboard.
- **ROI e Inversiones** resueltos como `@property` sobre el modelo `Inversion` (ganancia neta, margen %, ROI %,
  capital de reinversión vs. ganancia libre), para que nunca se dupliquen fórmulas entre vistas y templates.
- **`UniqueConstraint`** en `RegistroServicio` (tipo + mes + año) evita registrar el mismo servicio dos veces en el
  mismo periodo por error.
- Todas las apps quedan **desacopladas** (`accounts`, `finanzas`, `servicios`, `inversiones`) para que la Fase 2
  (login/permisos) y la Fase 3 (vistas/templates) puedan avanzar app por app sin romper las demás.

### Siguiente paso: Fase 2
Sistema de login, permisos por rol (`Admin` vs `Familiar`) y panel de administración personalizado.
