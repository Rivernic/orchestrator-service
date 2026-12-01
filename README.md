# orchestrator-service

Microservicio orquestador: coordina llamadas a otros microservicios del sistema
académico distribuido. Hoy consulta el estado de `document_service` con Retry y
Circuit Breaker. Ver el repo de infraestructura
[`proyecto_desarrollo`](https://github.com/agussalcedo/proyecto_desarrollo) para
levantar el stack completo con Traefik, Consul y MongoDB.

## Qué hace

- Expone `/orchestrator/status`, que agrega el estado de sus dependencias.
- Llama a `document_service` vía HTTP con timeouts, Retry (backoff exponencial)
  y Circuit Breaker, para no insistir contra un servicio caído.

## Estructura

```
orchestrator_service/
├── core/       configuración (Settings)
├── clients/    cliente HTTP genérico con Retry + Circuit Breaker, y cache TTL
├── schemas/    contratos HTTP (Pydantic)
├── services/   lógica de orquestación
└── routes/     endpoints FastAPI
tests/
```

## Endpoints

| Método | Ruta | Qué hace |
| --- | --- | --- |
| `GET` | `/orchestrator/health/live` | Liveness: el proceso está vivo |
| `GET` | `/orchestrator/health/ready` | Readiness: consulta el readiness de `document_service` |
| `GET` | `/orchestrator/status` | Estado del orquestador y de cada dependencia (`ready` / `not_ready` / `unreachable` / `circuit_open`) |

Documentación interactiva en `/orchestrator/docs` una vez levantado.

## Resiliencia

- **Retry**: hasta 3 intentos con backoff exponencial (0.2s, 0.4s, ... tope 2s
  + jitter). Solo ante errores de red, timeouts o `5xx`. Los `POST` solo se
  reintentan si el pedido nunca llegó al servidor.
- **Circuit Breaker**: abre tras 5 fallos seguidos, espera 30s antes de un
  intento de prueba (semiabierto). Una llamada que agota sus reintentos cuenta
  como un solo fallo. Para probarlo a mano hay que consultar
  `/orchestrator/status` espaciando los pedidos más de 2 s (el TTL del caché);
  si no, se devuelve el valor guardado y no se cuenta ningún fallo nuevo.
- **Cache**: el último estado conocido de `document_service` se reutiliza
  durante `STATUS_CACHE_TTL_SECONDS` (2s por defecto) en vez de volver a
  preguntarle. `/orchestrator/status` y `/orchestrator/health/ready`
  consultan lo mismo, y puede pegarles más de un cliente a la vez (un monitor
  externo, una prueba de carga, un humano mirando Swagger): la caché evita
  pedidos HTTP duplicados dentro de esa ventana. Ojo: el healthcheck de Docker
  y el check de Consul usan `/orchestrator/health/live`, que no pasa por acá. El TTL es a propósito
  muchísimo más corto que `CIRCUIT_RECOVERY_SECONDS`, así que nunca retrasa
  la detección de una caída o recuperación real — ver `clients/cache.py`.

Ver `.env.example` para los valores por defecto de cada timeout/umbral.

## Correr standalone (desarrollo)

```bash
cp .env.example .env
pip install -r requirements-dev.txt
uvicorn orchestrator_service.main:app --reload
pytest tests/ -v
```

Para probar contra un `document_service` real hace falta tenerlo corriendo
(ver su propio README) y ajustar `DOCUMENT_SERVICE_URL`.

## Correr como parte del stack completo

Este repo se construye como imagen Docker desde el `docker-compose.yml` del
repo de infraestructura, que espera encontrarlo como carpeta hermana:

```
../document-service
../orchestrator-service
../proyecto_desarrollo   (este, con docker-compose.yml)
```

Ver el README de `proyecto_desarrollo` para los pasos completos de arranque.
