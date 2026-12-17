# Cloudflare backend para Alifonso

Este backend mantiene la clave de OpenAI fuera del navegador y guarda memoria/diario por usuario en D1. La identidad se valida con Cloudflare Access JWT; cada fila queda aislada por el claim `sub`.

## Estado
Código base preparado. **No está desplegado ni conectado todavía**: requiere una cuenta Cloudflare y configuración del propietario.

## Configuración
1. Crear un Worker y una base D1 llamada `alifonso-memory`.
2. Ejecutar `wrangler d1 execute alifonso-memory --remote --file=./migrations/0001_personal_items.sql`.
3. Completar `database_id` en `wrangler.toml`.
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
- La interfaz debe mostrar confirmación antes de guardar o borrar memoria.
- Las herramientas externas (correo, calendario, reservas, compras) no están conectadas: no se anuncian ni ejecutan desde este backend.
- El modo de voz en tiempo real requiere un flujo WebRTC con token efímero emitido por backend; aún no está incluido.
