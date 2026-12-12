# Puesta en marcha y distribución

Esta guía distingue la aplicación web instalable (PWA) de un APK Android firmado.

## Requisitos externos

- Proyecto Supabase activo.
- Cuenta de OpenAI API con facturación/configuración habilitada.
- Servicio web Render conectado al repositorio.
- HTTPS en el dominio final.

No pegues claves privadas en GitHub, en este documento ni en conversaciones. Las claves se configuran como secretos del servidor.

## 1. Preparar Supabase

1. Abre el proyecto Supabase.
2. En SQL Editor, revisa y ejecuta `supabase/schema.sql`.
3. En Authentication, habilita Email y define si exigirás confirmación de correo.
4. Copia Project URL y la clave publicable/anon para la configuración del servidor.
5. Conserva la clave service_role exclusivamente como secreto del backend.

El esquema crea las tablas iniciales. La gestión completa de recuerdos versionados y del Diario del príncipe todavía no está expuesta por endpoints; no debe anunciarse como función terminada.

## 2. Desplegar en Render

1. Crea un Web Service desde este repositorio o usa el Blueprint `render.yaml`.
2. Usa la raíz `backend`, build `pip install -r requirements.txt` y start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
3. Configura como secretos/variables privadas:
   - `OPENAI_API_KEY`
   - `OPENAI_MODEL` (un modelo disponible en tu cuenta)
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`
   - `SUPABASE_SERVICE_ROLE_KEY`
4. Espera a que el despliegue termine y comprueba `https://TU-DOMINIO/health`.
5. Abre `https://TU-DOMINIO/`. La interfaz debe mostrar el acceso de usuario.

La clave service_role tiene privilegios elevados. Debe permanecer únicamente en Render y las consultas del backend deben seguir filtradas por el identificador autenticado del usuario.

## 3. Instalar y compartir en Android

Una vez que el servicio esté desplegado con HTTPS:
1. Abre la URL final en Chrome para Android.
2. Inicia sesión o crea una cuenta.
3. En el menú de Chrome, elige **Instalar aplicación** o **Añadir a pantalla de inicio** (el texto puede variar).
4. Comparte la URL HTTPS con quien quieras invitar. Cada persona debe crear su propia cuenta.

La PWA ya incluye manifiesto, icono SVG y service worker. La instalación PWA no es un APK independiente: necesita conexión a Internet para conversar con el backend.

## 4. APK Android

No se incluye un APK firmado en este repositorio. Para compilar una aplicación Android compartible hay que fijar primero el dominio HTTPS definitivo y firmar el paquete con una clave Android propiedad del titular. No se debe fabricar una APK que apunte a un dominio provisional ni distribuir una compilación de depuración como versión final.

## Estado de funciones

Disponible en código: interfaz PWA, alta/inicio de sesión Supabase, conversación backend con OpenAI, persistencia de mensajes, tres modos, dictado y lectura en voz del navegador.

Pendiente de completar y probar: despliegue real, gestión de memoria y Diario del príncipe, exportación/borrado desde interfaz, voz natural bidireccional, sincronización labial/Live2D, notificaciones autorizadas y APK firmado.
