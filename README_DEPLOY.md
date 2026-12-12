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
| `DATABASE_URL` | la cadena de Neon/Supabase |
| `GOOGLE_OAUTH_CLIENT_ID` | ID de cliente OAuth de Google (opcional) |
| `GOOGLE_OAUTH_CLIENT_SECRET` | secreto OAuth de Google (opcional) |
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
  Añade como URI de redirección autorizada:
  `https://TU-DOMINIO/oauth/google/login/callback/` (local:
  `http://127.0.0.1:8000/oauth/google/login/callback/`). Google solo se muestra si
  ambas variables están configuradas. En producción, `TRUST_PROXY_SSL_HEADER=True`
  solo debe usarse detrás de un proxy confiable que establezca `X-Forwarded-Proto`.
  El login enlaza automáticamente una cuenta local únicamente cuando Google devuelve
  ese mismo correo como verificado.

## 7. Persistencia y respaldos

En desarrollo, la base SQLite se guarda en `db.sqlite3` en la raíz del proyecto. En
producción, los datos viven en el PostgreSQL indicado por `DATABASE_URL`; los archivos
subidos viven en Cloudinary cuando `USE_CLOUDINARY=True`. Los despliegues no hacen una
copia de seguridad por sí mismos: configura y verifica respaldos automáticos en el
proveedor de PostgreSQL y conserva copias independientes. La persistencia y el plazo
de retención dependen del proveedor y del plan elegido, no solo del código.
