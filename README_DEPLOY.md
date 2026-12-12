# Fase 5 — Acceso en red local y despliegue en la nube (gratis)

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
   personales antes de activar la separación por usuario.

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

## 4. Desplegar en Render (gratis)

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

## 5. Resumen de variables de entorno en producción

| Variable | Valor en producción |
|---|---|
| `SECRET_KEY` | una clave larga y secreta (no la de desarrollo) |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | el dominio que te da Render, ej. `finanzas-familia.onrender.com` |
| `TRUST_PROXY_SSL_HEADER` | `True` solo si la app está detrás de un proxy confiable |
| `DATABASE_URL` | la cadena de Neon/Supabase |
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

## 6. Registro, grupos y acceso con Google

- Los usuarios pueden registrarse en `/cuentas/registro/`; cada cuenta obtiene un
  espacio personal privado. En **Espacios financieros** se crean grupos y se comparte
  el código de invitación con quienes deben acceder. Todos los miembros pueden
  registrar y administrar las finanzas del grupo.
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

## 7. Restablecimiento de contraseña por correo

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

## 8. Persistencia y respaldos

En desarrollo, la base SQLite se guarda en `db.sqlite3` en la raíz del proyecto. En
producción, los datos viven en el PostgreSQL indicado por `DATABASE_URL`; los archivos
subidos viven en Cloudinary cuando `USE_CLOUDINARY=True`. Los despliegues no hacen una
copia de seguridad por sí mismos: configura y verifica respaldos automáticos en el
proveedor de PostgreSQL y conserva copias independientes. La persistencia y el plazo
de retención dependen del proveedor y del plan elegido, no solo del código.
