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

## 2. Base de datos en la nube: Neon o Supabase (PostgreSQL gratis)

1. Crea un proyecto en [neon.tech](https://neon.tech) o [supabase.com](https://supabase.com).
2. Copia la cadena de conexión (`postgres://usuario:password@host:5432/nombre_db`).
3. En las variables de entorno de producción (no en tu `.env` local), define:
   `DATABASE_URL=<esa cadena>`
4. `settings.py` ya está listo para esto: si `DATABASE_URL` existe, usa PostgreSQL;
   si no, usa SQLite. No hay que tocar código.
5. En el primer despliegue corre las migraciones (el `build.sh` ya lo hace automáticamente).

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
     `DATABASE_URL`, y las de Cloudinary si las usas.
4. Despliega. Render instala dependencias, corre `collectstatic` y `migrate` solo.
5. Crea el usuario administrador en producción (una sola vez), desde la consola de Render:
   `python manage.py seed_roles` y `python manage.py seed_categorias`.

## 5. Resumen de variables de entorno en producción

| Variable | Valor en producción |
|---|---|
| `SECRET_KEY` | una clave larga y secreta (no la de desarrollo) |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | el dominio que te da Render, ej. `finanzas-familia.onrender.com` |
| `DATABASE_URL` | la cadena de Neon/Supabase |
| `USE_CLOUDINARY` | `True` |
| `CLOUDINARY_*` | tus credenciales de Cloudinary |
