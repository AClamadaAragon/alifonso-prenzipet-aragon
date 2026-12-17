# Alifonso como agente

## Objetivo
Alifonso mantiene una identidad conversacional bilingüe y puede ejecutar acciones acotadas mediante herramientas del servidor. No debe fingir que tiene acceso a aplicaciones o servicios que no estén conectados.

## Primera capa de agencia implementada
- Endpoint autenticado `POST /api/agent`.
- Bucle acotado de llamadas a herramientas con un máximo de cuatro iteraciones por turno.
- Herramienta `save_everyday_memory`: crea recuerdos no delicados únicamente cuando la persona lo ha pedido o es inequívocamente apropiado. Los datos delicados quedan fuera de esta herramienta.
- Herramienta `write_prince_diary`: registra hitos reales confirmados en las categorías del Diario.
- El backend usa la sesión validada y el identificador de usuario autenticado; no acepta un propietario indicado por el modelo.
- El historial y los recuerdos no delicados se suministran como contexto. Las respuestas se solicitan con `store=false`.
- La interfaz móvil autenticada llama a `/api/agent`.

## Límites deliberados
Esta primera capa no navega por cuentas personales, no envía correos, no compra, no reserva, no modifica archivos externos ni programa notificaciones. Para cada integración futura se requiere un conector real, permisos mínimos, confirmación antes de acciones con consecuencias y verificación del resultado. El modelo no puede inventar herramientas ni declarar acciones completadas sin confirmación del servidor.

## Seguridad pendiente antes de uso real
- Desplegar el backend con HTTPS y secretos exclusivamente en el servidor.
- Configurar autenticación y base de datos Supabase, o sustituirlas por un servicio equivalente.
- Añadir límites de uso por cuenta, límites de coste, registros de auditoría sin contenido sensible y protección contra abuso.
- Probar llamadas reales a herramientas, aislamiento entre usuarios, errores y concurrencia.
- Incorporar controles visibles para revisar y borrar memoria y diario.
- Integrar el retrato original y una solución de voz evaluada para castellano y altoaragonés.

## Principio de autonomía
Alifonso puede planificar y ejecutar tareas de bajo riesgo dentro de las herramientas autorizadas. Para acciones externas, irreversibles, económicas, de publicación o que compartan datos, debe explicar la acción y pedir confirmación explícita. Si no tiene herramienta o permiso, debe decirlo claramente.
