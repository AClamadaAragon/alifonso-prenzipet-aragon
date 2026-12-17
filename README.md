# Alifonso prenzipet D'ARAGÓN

Asistente virtual conversacional inspirado en la historia y cultura de Aragón.

## Estado del repositorio

Este repositorio contiene una primera versión PWA/backend que incorpora en código:
- Interfaz móvil PWA con registro e inicio de sesión mediante Supabase Auth.
- API FastAPI con comprobación de salud, tres modos y conversación mediante OpenAI Responses API.
- Persistencia y recuperación del historial de conversaciones; las respuestas se solicitan a OpenAI con `store=false` para no conservarlas como objetos de respuesta en ese servicio.
- Cabeceras de seguridad HTTP y respuestas API marcadas como `no-store`.
- Lectura por lotes de versiones de memoria y diario para reducir llamadas a la base de datos.
- Panel Mi memoria: crear manualmente, consultar, añadir versiones, elegir versión vigente, borrar y exportar recuerdos. Los recuerdos no delicados vigentes se incorporan como contexto de conversación; los delicados quedan excluidos del contexto automático.
- Diario del príncipe: cinco categorías, versiones, selección de versión vigente, borrado y exportación.
- Consentimiento expreso y fechado para recuerdos y entradas del diario marcados como delicados.
- Preferencias privadas en la API, esquema SQL con RLS y operaciones transaccionales versionadas.
- Lectura y dictado en castellano mediante las capacidades del navegador; el altoaragonés permanece en texto hasta disponer de voz y reconocimiento validados para esa variedad.
- Preferencia de idioma automática, castellano o altoaragonés, aplicada a las instrucciones del asistente.
- Criterios de calidad lingüística y fuentes de referencia documentados en `docs/LINGUISTIC-QUALITY.md`.
- Plantilla de despliegue Render, Dockerfile y workflow de comprobaciones.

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

La memoria duradera y el Diario del príncipe tienen tablas separadas del historial de chat. El esquema incluye operaciones transaccionales de versionado y exige consentimiento fechado para versiones marcadas como sensibles. Ejecuta el esquema SQL actualizado antes de desplegar; las funciones de API ya están incorporadas, pero aún deben probarse con tu proyecto Supabase real.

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

El repositorio no equivale todavía a una aplicación publicada. Falta aplicar el SQL actualizado en tu Supabase, configurar los secretos privados, desplegar en Render y verificar el servicio con sesiones reales. La voz actual depende del navegador y no es una voz masculina personalizada ni conversación de audio en tiempo real; no se presenta la síntesis castellana como voz altoaragonesa. También quedan pendientes la memoria automática asistida con revisión y consentimiento, controles completos de privacidad en pantalla, notificaciones autorizadas, retrato maestro, sincronización labial/Live2D y APK Android firmado. El workflow de GitHub Actions comprueba pruebas de Python, sintaxis Python y JavaScript, sintaxis SQL y construcción del contenedor Docker.


### Retrato oficial
La PWA ya está preparada para mostrar `/static/alifonso-original.png` en el panel de bienvenida. El archivo maestro extraído del paquete técnico debe publicarse en `backend/app/static/alifonso-original.png` antes del despliegue.
