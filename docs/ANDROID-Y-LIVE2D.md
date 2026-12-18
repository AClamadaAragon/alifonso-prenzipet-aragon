# Alifonso en Android y camino Live2D

## PWA instalable (ya funcional)
- Manifest con iconos PNG del retrato original (192, 512 y maskable 512),
  `display: standalone`, service worker servido desde `/sw.js` con alcance `/`.
- En Chrome Android: menú ⋮ → «Instalar aplicación». Queda como app en la
  pantalla de inicio, a pantalla completa, sin barra del navegador.
- Necesita conexión para conversar (backend en Render + Supabase).

## Camino APK (preparado, sin firmar nada falso)
Cuando Jose lo pida y el dominio sea definitivo:
1. Generar el proyecto Android con Bubblewrap (TWA) apuntando a la PWA:
   `bubblewrap init --manifest https://alifonso-backend.onrender.com/static/manifest.webmanifest`
2. Publicar `/.well-known/assetlinks.json` en el backend con la huella
   SHA-256 del certificado de firma (endpoint pendiente de añadir entonces).
3. Firmar con una clave Android propiedad de A Clamada d'Aragón, guardada
   fuera del repositorio. Nunca distribuir un APK de depuración como final
   ni firmado con claves ajenas.
4. Probar el APK firmado en el Redmi de Jose antes de compartirlo.

## Preparado para Live2D
- El frontend aísla la presencia visual en `PrinceRenderer`
  (`backend/app/static/app.js`): hoy capas WebP animadas del retrato
  original con estados saludando/paseando/alegre/explicando/impaciente.
- Puntos de extensión ya definidos: `setState(estado)`,
  `setMouth(0..1)` (sincronía labial, futuro `ParamMouthOpenY`) y
  `lookAt(x,y)` (mirada, futuros `ParamEyeBallX/Y`, `ParamAngleX/Y`).
- Capas previstas del modelo: fondo, cuerpo, capa, cabeza, ojos, boca.
  El modelo Live2D debe construirse desde el retrato original
  (`backend/app/static/alifonso-original.png`), conservando cara, corona,
  ropa y capa roja/dorada; nunca sustituirlo por otro personaje.
- Al integrar Live2D (Cubism SDK for Web) solo cambia el renderizador:
  voz, modos, memoria, diario y valoración quedan intactos.
