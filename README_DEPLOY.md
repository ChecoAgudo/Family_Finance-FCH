# Fase 5 — Acceso en red local y despliegue en la nube (con opciones gratuitas)

## 1. Acceso desde los celulares de la familia (Wi-Fi de casa)

1. En la computadora donde corre el servidor, averigua su IP en la red local:
   - Linux/Mac: `hostname -I`
   - Windows: `ipconfig` (busca "Dirección IPv4")
2. Agrega esa IP a `ALLOWED_HOSTS` en tu `.env`, por ejemplo:
   `ALLOWED_HOSTS=127.0.0.1,localhost,192.168.1.23`
   (Django no acepta rangos tipo `192.168.0.0/16`, solo hosts exactos o `*`).
3. Levanta el servidor escuchando en todas las interfaces, no solo localhost:
   `python manage.py runserver 0.0.0.0:8000`
4. Desde el celular conectado al mismo Wi-Fi, abre `http://192.168.1.23:8000/`.

## 2. Base de datos en la nube: PostgreSQL administrado

1. Crea un proyecto en [neon.tech](https://neon.tech) o [supabase.com](https://supabase.com).
2. Copia la cadena de conexión (`postgres://usuario:password@host:5432/nombre_db`)
   y habilita las copias de seguridad/retención disponibles en el proveedor.
3. En las variables de entorno de producción (no en tu `.env` local), define:
   `DATABASE_URL=<esa cadena>`
4. `settings.py` ya está listo para esto: si `DATABASE_URL` existe, usa PostgreSQL;
   si no, usa el archivo local `db.sqlite3`. No uses SQLite ni el disco efímero de
   la aplicación como base de datos de producción.
5. En el primer despliegue corre las migraciones (el `build.sh` ya lo hace automáticamente).
   Las migraciones nuevas conservan los registros actuales y los asignan a espacios
   personales antes de activar la separación por usuario. La migración de roles de
   espacios conserva los permisos de propietarios y miembros ya existentes; los
   nuevos integrantes de grupos comienzan como observadores.

**Importante:** definir `DATABASE_URL` cambia a qué base se conecta Django, pero no
copia automáticamente registros de `db.sqlite3` a Neon. Si ya hay datos que deban
conservarse, haz una exportación/importación controlada y verifica los recuentos antes
de apuntar el servicio al nuevo PostgreSQL.

## 3. Imágenes en la nube: Cloudinary (recibos y comprobantes)

1. Crea una cuenta gratuita en [cloudinary.com](https://cloudinary.com).
2. Del dashboard copia: `Cloud name`, `API Key`, `API Secret`.
3. En las variables de entorno de producción:
   ```
   USE_CLOUDINARY=True
   CLOUDINARY_CLOUD_NAME=...
   CLOUDINARY_API_KEY=...
   CLOUDINARY_API_SECRET=...
   ```
4. `settings.py` ya cambia el storage de archivos automáticamente cuando `USE_CLOUDINARY=True`.
   En desarrollo local, deja `USE_CLOUDINARY=False` (usa `/media/` local).
   Los archivos nuevos se suben como activos **authenticated**. La aplicación comprueba
   la membresía del espacio antes de entregar el recibo y genera un enlace Cloudinary
   firmado que caduca en cinco minutos.
5. Si ya tenías imágenes en Cloudinary, primero respalda la base de datos. Con las
   credenciales configuradas, ejecuta `python manage.py secure_cloudinary_assets` para
   contar los archivos guardados y luego
   `python manage.py secure_cloudinary_assets --apply` para cambiar su entrega a
   `authenticated` e invalidar las URL públicas almacenadas en caché. La invalidación
   puede tardar unos minutos. Los enlaces firmados se pueden compartir mientras no
   hayan caducado; por eso duran solo cinco minutos. El comando requiere que esas
   imágenes ya estén en Cloudinary. Los archivos que solo existen en tu carpeta local
   `media/` deben cargarse a Cloudinary antes de importar sus registros a producción.

## 4. Desplegar en Render

1. Sube el proyecto a un repositorio de GitHub (ver sección de Git más abajo).
2. En [render.com](https://render.com) → New → Web Service → conecta el repo.
3. Configura:
   - **Build Command:** `./build.sh`
   - **Start Command:** (Render detecta el `Procfile` automáticamente)
   - **Variables de entorno:** `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS=tu-app.onrender.com`,
     `DATABASE_URL`, `TRUST_PROXY_SSL_HEADER=True`, y las de Cloudinary si las usas.
4. Despliega. Render instala dependencias, corre `collectstatic` y `migrate` solo.
5. Crea el usuario administrador en producción (una sola vez), desde una consola
   interactiva:
   ```
   python manage.py seed_roles
   python manage.py seed_categorias
   ```
6. Ejecuta `python manage.py check --deploy` con el mismo conjunto de variables antes
   de habilitar el sitio. Confirma que el dominio abre por HTTPS y que el proxy informa
   correctamente el protocolo; solo entonces conserva el HSTS de un año que se activa
   por defecto con `DEBUG=False`.

## 5. Qué poner en las variables y dónde obtenerlo

En desarrollo, copia `.env.example` a `.env` y edita el archivo local. En producción,
añade cada valor en el panel **Environment** del servicio, no subas `.env` al
repositorio ni copies credenciales en el código.

1. **`SECRET_KEY`**: genera una clave nueva desde PowerShell, en la carpeta del
   proyecto:
   ```
   .\venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```
   Pega el resultado como secreto privado. En producción `SECRET_KEY` es obligatoria;
   el servidor rechaza la clave de ejemplo y claves de menos de 50 caracteres.
2. **`DEBUG=False`**: escribe `False` tal cual, sin comillas. Al estar en producción,
   el proyecto activa HTTPS, cookies seguras y HSTS por defecto.
3. **`ALLOWED_HOSTS`**: copia el hostname que Render muestra para el servicio, sin
   `https://` ni rutas, por ejemplo `tu-app.onrender.com`. Si agregas un dominio
   propio, sepáralos con coma. No uses `*` en producción.
4. **`TRUST_PROXY_SSL_HEADER=True`**: úsalo en Render, cuyo proxy termina TLS antes de
   llegar a Django. No lo actives detrás de un proxy que no controles. El redirect a
   HTTPS y las cookies seguras se configuran automáticamente al usar `DEBUG=False`.
5. **`DATABASE_URL`**: crea una base PostgreSQL en Neon y copia la cadena de conexión
   que aparece en **Connect**. Si ofrece una conexión pooled, usa la recomendada para
   aplicaciones; conserva los parámetros TLS proporcionados por el proveedor. Pega la
   cadena completa solo en los secretos del servicio. No elijas SQLite para Render:
   su disco gratuito es efímero.
6. **Cloudinary**: en el Dashboard de Cloudinary abre el entorno del producto y copia
   **Cloud name**, **API Key** y **API Secret**. Configura esos tres valores y
   `USE_CLOUDINARY=True`. El secreto nunca se publica ni se comparte. Deja
   `USE_CLOUDINARY=False` para desarrollo local.
7. **Correo y Google OAuth** son opcionales para desplegar. Para correos de recuperación,
   consulta la sección 8. Para OAuth, registra el dominio y callback descritos en la
   sección 7.

Ejemplo mínimo de variables del servicio (reemplaza los marcadores por los valores de
tus proveedores; no pegues estos marcadores literalmente):

```env
SECRET_KEY=CLAVE_ALEATORIA_GENERADA
DEBUG=False
ALLOWED_HOSTS=tu-app.onrender.com
TRUST_PROXY_SSL_HEADER=True
DATABASE_URL=postgresql://USUARIO:CLAVE@HOST/BASE?sslmode=require
USE_CLOUDINARY=True
CLOUDINARY_CLOUD_NAME=TU_CLOUD_NAME
CLOUDINARY_API_KEY=TU_API_KEY
CLOUDINARY_API_SECRET=TU_API_SECRET
```

En Render configura cada línea por separado en **Environment**. Las URLs de base de
datos, las claves de Cloudinary y la `SECRET_KEY` son credenciales privadas.

## 6. Resumen de variables de entorno en producción

| Variable | Valor en producción |
|---|---|
| `SECRET_KEY` | clave aleatoria recién generada, mínimo 50 caracteres |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | el dominio que te da Render, ej. `finanzas-familia.onrender.com` |
| `TRUST_PROXY_SSL_HEADER` | `True` solo si la app está detrás de un proxy confiable |
| `DATABASE_URL` | la cadena de Neon/Supabase |
| `SECURE_HSTS_SECONDS` | por defecto 31536000 en producción; solo reducir mientras se verifica HTTPS |
| `GOOGLE_OAUTH_CLIENT_ID` | ID de cliente OAuth de Google (opcional) |
| `GOOGLE_OAUTH_CLIENT_SECRET` | secreto OAuth de Google (opcional) |
| `EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` |
| `EMAIL_HOST` | `smtp.gmail.com` (o tu proveedor SMTP) |
| `EMAIL_PORT` | `587` para TLS |
| `EMAIL_USE_TLS` | `True` |
| `EMAIL_HOST_USER` | cuenta usada para enviar correos |
| `EMAIL_HOST_PASSWORD` | contraseña de aplicación SMTP, nunca la contraseña normal |
| `DEFAULT_FROM_EMAIL` | remitente verificado de los correos |
| `USE_CLOUDINARY` | `True` |
| `CLOUDINARY_*` | tus credenciales de Cloudinary |

Los cambios de HSTS se deben hacer únicamente después de verificar que todo el dominio
funciona por HTTPS. `SECURE_HSTS_INCLUDE_SUBDOMAINS` y `SECURE_HSTS_PRELOAD` permanecen
desactivados de forma deliberada: solo actívalos si todos los subdominios también
soportan HTTPS permanentemente.

## 7. Registro, grupos y acceso con Google

- Los usuarios pueden registrarse en `/cuentas/registro/`; cada cuenta obtiene un
  espacio personal privado. En **Espacios financieros** se crean grupos y se comparte
  el código de invitación con quienes deben acceder. Al unirse, cada persona recibe
  el rol **Observador** (solo lectura); el administrador del grupo puede cambiar su
  rol a **Miembro** (puede registrar, editar y eliminar datos) o **Administrador**
  (permisos completos y asignación de roles). El icono de notificaciones muestra los
  avisos de los grupos y la actividad reciente del espacio activo.
- El administrador de cuentas activa o desactiva usuarios. Desactivar bloquea el
  acceso, pero conserva las finanzas personales y las operaciones creadas en grupos.
- Para activar Google, crea un cliente OAuth de tipo Web en Google Cloud y configura
  `GOOGLE_OAUTH_CLIENT_ID` y `GOOGLE_OAUTH_CLIENT_SECRET` como secretos del entorno.
  Pasos:
  1. En Google Cloud crea un proyecto y configura la pantalla de consentimiento OAuth.
     Si la aplicación está en modo de prueba, agrega tu Gmail como usuario de prueba.
  2. Crea un ID de cliente OAuth de tipo **Aplicación web**.
  3. Añade el origen del sitio (`https://TU-DOMINIO` en producción) y estas URI de
     redirección autorizadas:
     `https://TU-DOMINIO/oauth/google/login/callback/` (local:
     `http://127.0.0.1:8000/oauth/google/login/callback/`).
  4. Guarda el ID y secreto en las variables indicadas y reinicia/re-despliega la
     aplicación. **No los pegues en el código ni los compartas por chat.**
  5. El botón aparece solo si las dos variables están configuradas. Si no aparecen,
     la pantalla de login informa que OAuth aún no está habilitado.
  En producción, `TRUST_PROXY_SSL_HEADER=True` solo debe usarse detrás de un proxy
  confiable que establezca `X-Forwarded-Proto`. El login enlaza automáticamente una
  cuenta local únicamente cuando Google devuelve ese mismo correo como verificado.

## 8. Restablecimiento de contraseña por correo

Django no envía correo por tener un campo de email. Necesita un servidor SMTP. Sin
credenciales, en desarrollo el proyecto usa el backend de consola: imprime el correo
en la terminal donde corre Django, pero **no lo entrega a Gmail**. En producción el
backend usa SMTP y necesita configuración válida.

Para Gmail personal:

1. Confirma que el correo Gmail está guardado en el perfil de la cuenta del sistema.
   Django solo envía el restablecimiento a cuentas activas cuyo correo coincida y que
   tengan una contraseña local utilizable. Por seguridad, la página muestra el mismo
   mensaje aunque no encuentre una cuenta coincidente.
2. Activa la verificación en dos pasos de la cuenta Google.
3. En la configuración de seguridad de Google crea una **contraseña de aplicación**
   para correo. Si Google no ofrece esa opción (por ejemplo, algunas cuentas de
   Workspace), usa un proveedor SMTP autorizado por esa organización.
4. En el `.env` local configura, sin comillas:
   ```
   EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
   EMAIL_HOST=smtp.gmail.com
   EMAIL_PORT=587
   EMAIL_USE_TLS=True
   EMAIL_USE_SSL=False
   EMAIL_HOST_USER=tu-cuenta@gmail.com
   EMAIL_HOST_PASSWORD=CONTRASENA_DE_APLICACION
   DEFAULT_FROM_EMAIL=tu-cuenta@gmail.com
   EMAIL_TIMEOUT=15
   ```
   `EMAIL_HOST_PASSWORD` debe ser la contraseña de aplicación, no la contraseña
   normal de Gmail. Mantén `.env` fuera de Git.
5. Reinicia `runserver`. Para producción, agrega esos mismos valores como variables
   secretas en el panel del proveedor (por ejemplo, Render); no subas `.env`.
6. Prueba el envío desde PowerShell o una terminal:
   ```
   python manage.py shell -c "from django.core.mail import send_mail; from django.conf import settings; send_mail('Prueba del sistema', 'Correo de prueba', settings.DEFAULT_FROM_EMAIL, ['TU_GMAIL'])"
   ```
   Si el comando falla, revisa el error de autenticación/conexión que muestra la
   terminal y verifica el puerto, TLS, correo y contraseña de aplicación. Si termina
   correctamente, solicita el restablecimiento desde **¿Olvidé mi contraseña?**.

Las cuentas creadas únicamente con Google normalmente no tienen contraseña local;
deben iniciar sesión con Google. Si una persona registró una cuenta local, el correo
de restablecimiento solo llegará al email guardado en esa cuenta.

## 9. Costos y límites de las opciones gratuitas

Se puede empezar con servicios gratuitos, pero no se garantiza que toda la aplicación
sea gratuita para siempre ni que el plan gratis sea apropiado para datos financieros
de producción. Límites y precios cambian; revisa las páginas oficiales antes de
desplegar:

- **Render Free** no tiene disco persistente para la base SQLite ni las imágenes. El
  servicio web se duerme tras 15 minutos sin tráfico y tarda alrededor de un minuto en
  volver. El plan da 750 horas gratuitas por espacio de trabajo al mes. Render indica
  que sus instancias gratuitas son para pruebas y proyectos personales, no para
  producción. [Límites oficiales de Render](https://render.com/docs/free).
- **Neon Free** ofrece actualmente 100 CU-horas, 1 GB de PostgreSQL y 5 GB de tráfico
  mensual por proyecto; el cómputo se pausa después de cinco minutos sin uso y se
  suspende si se agota la cuota. [Límites oficiales de Neon](https://neon.com/faqs/free-plan-limits-and-quotas).
- **Cloudinary Free** ofrece actualmente 25 créditos mensuales compartidos: un crédito
  equivale a 1 GB de almacenamiento, 1 GB de entrega o 1000 transformaciones. Vigila
  el consumo de fotos y tráfico. [Planes oficiales de Cloudinary](https://cloudinary.com/documentation/pricing.md).
- **Email Gmail y Google OAuth** pueden usarse sin una factura para un proyecto pequeño,
  sujetos a las cuotas, políticas y condiciones de Google. Un dominio propio puede
  tener costo aparte.

Para una prueba de bajo tráfico, Render + Neon + Cloudinary pueden mantenerse dentro
de sus cuotas gratuitas; el servicio puede dormirse o suspenderse al superar límites.
Antes de guardar información financiera real, configura respaldos y evalúa un plan con
persistencia, disponibilidad y soporte acordes al riesgo.

## 10. Persistencia y respaldos

En desarrollo, la base SQLite se guarda en `db.sqlite3` en la raíz del proyecto. En
producción, los datos viven en el PostgreSQL indicado por `DATABASE_URL`; los archivos
subidos viven en Cloudinary cuando `USE_CLOUDINARY=True`. Los despliegues no hacen una
copia de seguridad por sí mismos: configura y verifica respaldos automáticos en el
proveedor de PostgreSQL y conserva copias independientes. La persistencia y el plazo
de retención dependen del proveedor y del plan elegido, no solo del código.
