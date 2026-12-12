# Alifonso prenzipet D'ARAGÓN

Asistente virtual conversacional inspirado en la historia y cultura de Aragón.

## Estado actual

Este repositorio contiene el primer esqueleto versionado del backend. Incluye:
- API FastAPI con comprobación de salud.
- Perfil de personalidad e instrucciones base de Alifonso.
- Configuración mediante variables de entorno.
- Dependencias y guía de ejecución local.

**Todavía no incluye** conexión real con OpenAI, autenticación, memoria persistente, voz, notificaciones ni integración Live2D. Esas funciones se incorporarán y probarán por etapas.

## Ejecutar localmente

Requiere Python 3.11 o superior.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

En Windows, activa el entorno con `.venv\\Scripts\\activate`.

La API estará disponible en `http://127.0.0.1:8000` y la documentación en `/docs`.

## Configuración

Copia `backend/.env.example` a `backend/.env` cuando se añadan integraciones que requieran credenciales. No subas nunca claves reales al repositorio.

## Principios del proyecto

- Conservar fielmente la imagen maestra del personaje; no sustituirla por retratos genéricos.
- Diferenciar hechos históricos documentados y leyendas.
- Responder en castellano de España o aragonés según el idioma de la conversación.
- No iniciar conversaciones espontáneas; la iniciativa de Alifonso se limita a conversaciones ya abiertas por el usuario.
- La memoria será editable y versionada. Los datos delicados requerirán consentimiento expreso.
- Proteger los datos y las credenciales desde el diseño.
