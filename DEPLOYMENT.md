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
4. En Authentication > URL Configuration, establece la URL HTTPS final como Site URL y añádela también a Redirect URLs (incluida la ruta raíz `/`) para que funcionen la confirmación y la recuperación de contraseña.
5. Copia Project URL y la clave publicable/anon para la configuración del servidor.
6. Conserva la clave service_role exclusivamente como secreto del backend.

El esquema crea las tablas, activa RLS y añade funciones transaccionales para conservar versiones de recuerdos y del diario, junto con el registro atómico del consentimiento para datos delicados. Es idempotente para su actualización: si ya ejecutaste una versión anterior, vuelve a ejecutar el archivo completo actualizado para aplicar los cambios.

## 2. Desplegar en Render

1. Crea un Web Service desde este repositorio o usa el Blueprint `render.yaml`.
2. Usa la raíz `backend`, build `pip install -r requirements.txt` y start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
3. Configura como secretos/variables privadas:
   - `OPENAI_API_KEY`
   - `OPENAI_MODEL` (un modelo disponible en tu cuenta)
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`
   - `SUPABASE_SERVICE_ROLE_KEY`
4. Espera a que el despliegue termine. Render asigna un dominio `onrender.com` y gestiona automáticamente el certificado TLS. Comprueba `https://TU-DOMINIO/health` (proceso activo) y `https://TU-DOMINIO/ready` (credenciales obligatorias configuradas; debe responder `ready`). Si `/health` funciona pero `/ready` devuelve 503, revisa los secretos privados del servicio. Si usas dominio propio, añádelo en Settings > Custom Domains y configura el DNS que indique Render antes de cambiar la Site URL de Supabase.
5. Abre `https://TU-DOMINIO/`. La interfaz debe mostrar el acceso de usuario. No compartas la URL HTTP ni desactives la protección HTTPS.

La clave service_role tiene privilegios elevados. Debe permanecer únicamente en Render y las consultas del backend deben seguir filtradas por el identificador autenticado del usuario.

## 3. Retrato oficial

La interfaz ya apunta a `/static/alifonso-original.png`. El retrato maestro se ha extraído de `Ficha_tecnica_Alifonso.pdf` conservando su canal alfa. Antes de desplegar, añade el archivo `alifonso-original.png` en `backend/app/static/` del repositorio. Si el archivo aún no está publicado, la interfaz mostrará un aviso y la aplicación seguirá funcionando.

## 4. Instalar y compartir en Android

Una vez que el servicio esté desplegado con HTTPS:
1. Abre la URL final en Chrome para Android.
2. Inicia sesión o crea una cuenta.
3. En el menú de Chrome, elige **Instalar aplicación** o **Añadir a pantalla de inicio** (el texto puede variar).
4. Comparte la URL HTTPS con quien quieras invitar. Cada persona debe crear su propia cuenta.

La PWA ya incluye manifiesto, icono SVG y service worker. La instalación PWA no es un APK independiente: necesita conexión a Internet para conversar con el backend.

## 5. APK Android

No se incluye un APK firmado en este repositorio. Para compilar una aplicación Android compartible hay que fijar primero el dominio HTTPS definitivo y firmar el paquete con una clave Android propiedad del titular. No se debe fabricar una APK que apunte a un dominio provisional ni distribuir una compilación de depuración como versión final.

## Estado de funciones

Disponible en el repositorio: interfaz PWA, alta/inicio de sesión Supabase, conversación backend con OpenAI, persistencia de mensajes, tres modos, dictado y lectura mediante la voz disponible en el navegador; API autenticada para crear manualmente, consultar, versionar, seleccionar y borrar recuerdos y entradas del diario; los recuerdos no delicados vigentes se usan como contexto de conversación, mientras que los delicados no se inyectan automáticamente; consentimiento expreso para recuerdos y entradas delicadas; exportación de ambos archivos en JSON.

Pendiente de validar o implementar: ejecución del SQL actualizado en el proyecto real, configuración de secretos en Render y pruebas en producción; controles de preferencias y privacidad más completos en la interfaz; la preferencia de idioma (automático, castellano o aragonés) y el borrado completo confirmado del diario ya están disponibles en el código; memoria automática asistida con revisión/consentimiento; voz natural bidireccional, sincronización labial/Live2D, notificaciones autorizadas, publicación del archivo del retrato maestro en el repositorio y APK firmado. La voz actual es la del sistema del navegador, no una voz personalizada de Alifonso.
