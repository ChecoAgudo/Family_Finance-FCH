# Sistema Web de Administración Financiera Familiar e Inversiones

Proyecto organizado en **5 fases**, con registro independiente, finanzas personales
y espacios grupales añadidos después de la fase inicial. Las 5 fases originales ya están construidas, probadas y entregadas en
este repositorio. Cada fase quedó además como un **commit de git independiente**
(ver sección "Cómo no perder tus cambios" más abajo) para que puedas revisar,
modificar y probar cada una por separado sin perder tu propio trabajo.

## Mapa de las 5 fases

| Fase | Qué agrega | Apps/archivos principales |
|---|---|---|
| **1** | Estructura del proyecto, modelos de base de datos, `settings.py`, seeds iniciales | `accounts`, `finanzas`, `servicios` (datos históricos), `inversiones` |
| **2** | Login, roles y panel personalizado; ahora incluye registro independiente y Google opcional | `accounts/`, `templates/registration/` |
| **3** | Módulos separados de Ingresos y Gastos, con foto de comprobante | `finanzas/`, `servicios/views.py`, `templates/finanzas/` |
| **4** | Inversiones, ventas, gastos operativos y cálculo de ROI | `inversiones/` (forms, views, urls, templates) |
| **5** | Dashboard con gráficos Chart.js, acceso por Wi-Fi de casa, guía de despliegue | `family_finance/views.py` (`dashboard`), `templates/dashboard.html`, `README_DEPLOY.md` |

### Fase 1 — Cimientos
Diseño de base de datos completo: `Usuario` (con rol), `Categoria`/`Movimiento`
(ingresos y egresos), `RegistroServicio` (Luz/Agua/Gas/Internet/Mercado),
`Inversion`/`GastoOperativo`/`Venta`. Todas las fórmulas de negocio (saldo
familiar, promedios, ROI) viven como `@property`/`classmethod` en los modelos,
para que las fases siguientes solo las *usen*, nunca las reescriban.

### Fase 2 — Seguridad
`django.contrib.auth` + un campo `rol` propio. `accounts/mixins.py` y
`accounts/decorators.py` contienen los controles por rol; `accounts/space_utils.py`
valida la pertenencia al espacio financiero activo para aislar las vistas y consultas.
El registro público siempre crea cuentas de tipo Familiar; la cuenta administradora se
prepara desde el comando interactivo `seed_roles`.

### Fase 3 — Ingresos y Gastos
Las pantallas de Ingresos y Gastos comparten el modelo `Movimiento`, pero cada
módulo lista, crea, edita y elimina únicamente su tipo. La categoría se limita
también en el servidor para impedir registrar un egreso desde Ingresos o viceversa.
Cada listado permite combinar filtros por categoría y periodo: semana, mes,
año o un rango personalizado inclusivo. El importe del encabezado corresponde
al rango y categoría seleccionados; también se puede volver a mostrar el total
histórico con la opción para limpiar el periodo.
Las categorías adicionales se instalan mediante una migración de datos y también
se incluyen en `seed_categorias`.
El CRUD usa `ModelForm` + `ClearableFileInput` con
`capture="environment"` (abre la cámara del celular directo). La compresión
de imágenes vive en `family_finance/image_utils.py` y se llama desde el
`save()` del modelo. Los registros antiguos de Servicios básicos se conservan en
la base de datos, pero ya no participan en el flujo actual ni en el dashboard.

### Fase 4 — Inversiones
La app de inversiones usa `forms.py` + `views.py` con CBVs + `urls.py`. El
detalle de un lote (`inversion_detail.html`) tiene dos formularios anidados
(`GastoOperativoForm`, `VentaForm`) que postean a sus propias URLs y vuelven
al mismo detalle.

### Fase 5 — Dashboard y salida a producción
`dashboard()` en `family_finance/views.py` reemplaza la pantalla temporal de
la Fase 2: agrega los datos reales de los módulos financieros y los sirve como
JSON embebido para que Chart.js (vía CDN) dibuje el comparativo mensual, las
distribuciones de Ingresos y Gastos por categoría, y la evolución mensual de
cada categoría durante los últimos seis meses. Esta última permite seleccionar
el tipo de movimiento, respeta el espacio financiero activo y actualiza el
gráfico sin recargar la página.
`README_DEPLOY.md` cubre Wi-Fi local, Render, Neon/Supabase y
Cloudinary — son solo variables de entorno, el código ya está listo.

### Cuentas personales y espacios grupales
Cada cuenta nueva recibe un espacio personal privado. Los movimientos e inversiones
pertenecen al espacio seleccionado, por lo que un usuario no ve las finanzas de otra
persona. Los grupos comparten sus propios datos entre miembros
que se unen con un código de invitación y reciben inicialmente el rol **Observador**.
El administrador del grupo puede consultar la lista de miembros y asignar los roles
**Administrador**, **Miembro** u **Observador**: los observadores solo consultan los
datos; los miembros pueden registrar, editar y eliminar operaciones; los
administradores también controlan los roles. El icono global de notificaciones reúne
los avisos de los grupos y la actividad reciente del espacio activo. El administrador
de cuentas puede desactivar cuentas; la operación conserva su historial financiero.
El acceso con Google es opcional y requiere las credenciales OAuth del despliegue
(ver `README_DEPLOY.md`).

---

## Cómo probar cada fase por separado

No necesitas copiar y pegar carpetas nunca más: el repo ya tiene el
historial completo en git.

```bash
git log --oneline
# 58a41f6 Fase 5: dashboard con Chart.js, acceso por Wi-Fi de casa y guía de despliegue
# 09eac10 Fase 4: módulo de Servicios Básicos (promedios/alertas) y módulo de Inversiones/Ventas (ROI)
# f0e6ac3 Fase 3: registro de ingresos/egresos con foto de recibo (compresión Pillow) y permisos
# 9f1a128 Fase 1 y 2: estructura inicial, modelos, seeds, login y permisos por rol
```

- **Ver solo el código de una fase:** `git show <hash>` o `git show <hash> -- ruta/archivo.py`
- **Volver temporalmente a cómo estaba el proyecto en una fase anterior** (para
  probarlo tal cual, sin tus cambios posteriores): `git checkout <hash>` (y
  `git checkout main` para volver a la versión completa).
- **Ver qué cambió entre dos fases:** `git diff <hash_fase_a> <hash_fase_b>`

## Cómo NO perder tus cambios (tu problema original)

Lo que te estaba pasando: cada vez que te mandaba un zip nuevo y lo
descomprimías encima de tu carpeta, se perdían tus propias modificaciones
porque no había ningún sistema llevando el control de versiones. La
solución no es que te siga mandando zips — es que **tú también uses git
desde ahora**, tanto para tus cambios como para los míos:

```bash
# Después de descomprimir este zip (ya trae su propio historial de 5 commits):
cd family_finance
git log --oneline        # confirmas que ves las fases

# Haces tus propios cambios, pruebas, y cuando algo te funciona:
git add -A
git commit -m "Ajusté el formulario de movimiento a mi gusto"

# Si más adelante yo te doy código nuevo (una Fase 6, una corrección, etc.)
# y quieres integrarlo sin perder lo tuyo, pégalo encima y simplemente:
git status                # te muestra qué archivos cambiaron
git diff                  # ves exactamente qué te estoy cambiando
git add -A && git commit -m "Fase 6: lo que corresponda"
```

Con esto, **nunca más se sobreescribe nada sin que tú lo veas primero**:
git te muestra el diff antes de que decidas aceptarlo, y siempre puedes
volver a cualquier commit anterior si algo sale mal (`git checkout <hash>`).

---

## Árbol de directorios completo (las 5 fases)

```
family_finance/
├── .git/                          <- historial completo (un commit por fase)
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
├── Procfile                       <- Fase 5 (Render)
├── build.sh                       <- Fase 5 (Render)
├── README.md                      <- este archivo
├── README_DEPLOY.md               <- Fase 5: Wi-Fi local + Render + Neon/Supabase + Cloudinary
├── family_finance/
│   ├── settings.py
│   ├── urls.py
│   ├── views.py                   <- dashboard (Fase 5) + vista solo-admin de prueba (Fase 2)
│   ├── image_utils.py              <- compresión Pillow compartida (Fase 3)
│   └── wsgi.py / asgi.py
├── accounts/                      <- Usuarios, espacios personales/grupales y permisos
│   ├── models.py / forms.py / views.py / urls.py
│   ├── signals.py / space_utils.py / admin.py
│   ├── migrations/ / tests.py
│   └── management/commands/seed_roles.py
├── finanzas/                      <- Categoria/Movimiento (Fase 1), CRUD (Fase 3)
│   ├── models.py / admin.py / forms.py / views.py / urls.py
│   └── management/commands/seed_categorias.py
├── servicios/                     <- RegistroServicio + promedios (Fase 1), CRUD (Fase 4)
│   └── models.py / admin.py / forms.py / views.py / urls.py
├── inversiones/                   <- Inversion/Gasto/Venta + ROI (Fase 1), CRUD (Fase 4)
│   └── models.py / admin.py / forms.py / views.py / urls.py
├── templates/
│   ├── base.html, dashboard.html (Fase 5)
│   ├── registration/login.html, signup.html
│   ├── accounts/ (espacios y gestión de usuarios)
│   └── finanzas/, servicios/, inversiones/ (Fase 3 y 4)
└── media/recibos/
```

## Comandos para arrancar desde cero

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # y edita SECRET_KEY
python manage.py migrate
python manage.py seed_roles
python manage.py seed_categorias
python manage.py runserver 0.0.0.0:8000
```

No hay credenciales predeterminadas. Para crear el primer administrador ejecuta
`python manage.py seed_roles` en una terminal interactiva; el comando solicita
usuario, correo y una contraseña segura sin imprimirla. Los usuarios nuevos se
registran desde la pantalla de inicio de sesión y reciben únicamente el rol
Familiar.
