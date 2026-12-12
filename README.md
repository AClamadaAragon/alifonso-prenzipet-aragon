# Alifonso prenzipet D'ARAGÓN

Asistente virtual conversacional inspirado en la historia y cultura de Aragón.

## Estado del repositorio

Este repositorio contiene una primera versión de backend que ya incorpora:
- API FastAPI con comprobación de salud y listado de modos.
- Autenticación de sesiones mediante Supabase Auth (token Bearer).
- Endpoint de conversación con OpenAI Responses API.
- Persistencia de conversaciones y mensajes en Supabase.
- Esquema SQL inicial para conversaciones, memoria versionada, diario, consentimientos y preferencias.
- Plantilla de despliegue para Render y pruebas de personalidad.

**No está desplegado ni configurado todavía.** Para activar el chat hacen falta un proyecto Supabase con el esquema aplicado, credenciales de servidor y una clave de OpenAI API. No se han añadido claves reales al repositorio.

## Ejecutar el backend

Requiere Python 3.11 o superior.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

En Windows: `.venv\\Scripts\\activate`.

La API local se sirve en `http://127.0.0.1:8000`; documentación interactiva en `/docs`.

## Variables de entorno del servidor

Configura estas variables en el entorno privado del servidor (no en el frontend):

- `OPENAI_API_KEY`: clave de OpenAI API.
- `OPENAI_MODEL`: modelo disponible en la cuenta.
- `SUPABASE_URL`: URL del proyecto Supabase.
- `SUPABASE_ANON_KEY`: clave pública usada para verificar sesiones con Supabase Auth.
- `SUPABASE_SERVICE_ROLE_KEY`: clave privilegiada, exclusivamente en backend y nunca en GitHub ni en el navegador.

Puedes usar `backend/.env.example` como plantilla, sin rellenarla con secretos en el repositorio.

## Base de datos

El esquema inicial está en `supabase/schema.sql`. Debe revisarse y ejecutarse en el SQL Editor del proyecto Supabase antes de activar el endpoint de chat.

El backend valida el token del usuario con Supabase Auth y filtra todas las operaciones de datos por su identificador. La clave service-role permite omitir RLS, por lo que su protección depende de mantenerla exclusivamente en el servidor y de conservar los filtros de propietario en cada consulta.

La memoria duradera y el Diario del príncipe tienen tablas separadas del historial de chat. El esquema prepara el versionado y exige consentimiento fechado para versiones marcadas como sensibles. Las operaciones de gestión de memoria y diario aún deben implementarse antes de utilizar esas tablas.

## Comportamiento del personaje

- Castellano de España y aragonés altoaragonés, adaptándose al idioma de la conversación.
- Diferencia hechos históricos documentados y leyendas.
- Puede tomar iniciativa dentro de una conversación ya iniciada, pero no inicia conversaciones espontáneas.
- Personalidad natural y equilibrada.
- La imagen maestra del personaje debe conservarse fielmente; no se sustituye por una imagen genérica.

## Pruebas

Desde `backend/`:

```bash
pytest
```

## Funciones todavía pendientes

No están implementadas ni deben darse por operativas: registro visual de usuario, interfaz PWA conectada, gestión completa de memoria y diario, exportación y borrado desde panel, voz bidireccional, sincronización labial/Live2D, notificaciones y despliegue de producción.
