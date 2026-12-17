# Cloudflare backend para Alifonso

Este backend mantiene la clave de OpenAI fuera del navegador y guarda memoria/diario por usuario en D1. La identidad se valida con Cloudflare Access JWT; cada fila queda aislada por el claim `sub`.

## Estado
El Worker y la PWA ya tienen una primera integración de código: el chat del navegador llama a `/api/agent` y la clave de OpenAI permanece en el Worker. **El servicio aún no está operativo** hasta desplegarlo, configurar Cloudflare Access, añadir el secreto `OPENAI_API_KEY` y comprobar el endpoint. La memoria persistente requiere además crear D1 y aplicar la migración.

## Configuración
1. Crear un Worker y una base D1 llamada `alifonso-memory`.
2. Ejecutar `wrangler d1 execute alifonso-memory --remote --file=./migrations/0001_personal_items.sql`.
3. Completar `database_id` en `wrangler.toml` y añadir el binding `DB` con nombre `alifonso-memory`.
4. Crear un hostname para el Worker (por ejemplo, `alifonso-api.<tu-dominio>`), proteger ese hostname con una aplicación Cloudflare Access y registrar su Application AUD y el team domain. El navegador iniciará sesión en Access al llamar al hostname protegido; la interfaz deberá usar `credentials: "include"` y el Worker permitirá credenciales solo desde el origen exacto de GitHub Pages. No basta con proteger únicamente el panel de Cloudflare.
5. Configurar variables/secrets del Worker: `ACCESS_TEAM_DOMAIN`, `ACCESS_AUD`, `APP_ORIGIN` (el origen es `https://josesusk.github.io`) y `OPENAI_API_KEY` (esta última con `wrangler secret put OPENAI_API_KEY`).
6. Desplegar con `npx wrangler deploy`.

## Endpoints
- `GET /api/health`: comprobación pública del Worker.
- `GET /api/memory`: devuelve recuerdos y diario del usuario autenticado.
- `POST /api/memory`: crea un elemento si `confirmed:true` y el usuario está autenticado.
- `DELETE /api/memory`: elimina un elemento propio solo con `confirmed:true`.
- `POST /api/agent`: proxy autenticado a OpenAI Responses API; la clave vive solo en el Worker.

## Seguridad pendiente antes de producción
- Configurar Cloudflare Access y probar el flujo real de inicio de sesión, cookies, CORS y verificación JWT desde la web publicada.
- Añadir rate limiting/cuotas y límites de coste por usuario antes de abrir el servicio a terceros. Los límites de tamaño y validación de roles del cuerpo ya están implementados en el Worker.
- Añadir limitación de frecuencia y límites de tamaño/coste por usuario.
- La interfaz ya permite consultar y añadir recuerdos/entradas del Diario con confirmación explícita. Si D1 está conectado, lee y guarda los elementos en el servidor autenticado; si no está disponible, conserva el alta local en el dispositivo. Los elementos locales antiguos todavía no se migran automáticamente a D1.
- Las herramientas externas (correo, calendario, reservas, compras) no están conectadas: no se anuncian ni ejecutan desde este backend.
- El modo de voz en tiempo real requiere un flujo WebRTC con token efímero emitido por backend; aún no está incluido.


## Despliegue desde Cloudflare Workers Builds (GitHub)

El repositorio es un monorepo. Al importar el repositorio en Cloudflare, configura:

- Worker name: `alifonso-prenzipet-aragon` (debe coincidir exactamente con `name` en `wrangler.toml`).
- Production branch: `main`.
- Root directory: `cloudflare`.
- Build command: dejar vacío.
- Deploy command: `npm run deploy`.
- Preview command: dejar el valor predeterminado o desactivarlo hasta configurar recursos de preview.

El directorio `cloudflare` incluye `package.json`, que fija Wrangler como dependencia de desarrollo y define el script de despliegue. Workers Builds instala esa dependencia y ejecuta el comando de despliegue.

El primer despliegue del Worker sin D1 puede publicar el endpoint de salud; los endpoints de memoria y el contexto persistente del agente requieren crear D1, configurar el binding `DB` y aplicar la migración. No añadas claves API ni contraseñas en GitHub ni en variables de compilación. Los secretos de ejecución se configuran después en el Worker, dentro de Variables and Secrets.
