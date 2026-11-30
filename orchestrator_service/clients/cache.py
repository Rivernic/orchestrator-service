"""
Cache - Infrastructure Layer
TTL cache en memoria para el estado de las dependencias.

Por qué hace falta: `/orchestrator/status` y `/orchestrator/health/ready`
preguntan lo mismo (¿está listo document_service?) y en producción los
pegan varios clientes a la vez: el healthcheck de Docker, Traefik al elegir
a qué réplica mandar, y quien sea que mire el panel. Sin caché, cada uno
de esos pedidos dispara una llamada HTTP nueva contra document_service -
carga evitable para una pregunta cuya respuesta no cambia en milisegundos.

Por qué el TTL es corto (segundos, no minutos): esto NO reemplaza al
Circuit Breaker. El breaker decide si se puede intentar llamar; la caché
solo evita llamar de nuevo en la misma ventana cuando ya se sabe la
respuesta. Un TTL mucho menor que `CIRCUIT_RECOVERY_SECONDS` asegura que
la caché nunca retrase la detección de una recuperación real.

Fail-open por diseño: si algo sale mal acá, la única consecuencia es una
llamada HTTP de más (lo que pasaría sin caché). Nunca debe ser la causa de
que un pedido falle.
"""
import time
from typing import Callable, Generic, Optional, TypeVar

T = TypeVar("T")


class TTLCache(Generic[T]):
    """Guarda un único valor con expiración por tiempo (sin librerías externas).

    Una sola entrada alcanza hoy (una sola dependencia, `document_service`);
    si se agregan más dependencias, pasar a guardar por clave es directo.
    """

    def __init__(self, ttl_seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        if ttl_seconds < 0:
            raise ValueError("ttl_seconds no puede ser negativo")
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._value: Optional[T] = None
        self._expires_at: float = 0.0

    def get(self) -> Optional[T]:
        """None si no hay valor guardado o si ya expiró (fail-open: se trata como miss)."""
        if self._value is None or self._clock() >= self._expires_at:
            return None
        return self._value

    def set(self, value: T) -> None:
        self._value = value
        self._expires_at = self._clock() + self._ttl_seconds
