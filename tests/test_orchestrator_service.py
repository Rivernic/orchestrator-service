"""
Tests de OrchestratorService: cómo traduce los errores del cliente al
estado que informa el health check, y cómo cachea ese estado.
"""
import httpx
import pytest

from orchestrator_service.clients.cache import TTLCache
from orchestrator_service.clients.resilience import CircuitOpenError
from orchestrator_service.services.orchestrator_service import OrchestratorService


class ClienteFalso:
    """Reemplaza al MicroserviceClient: siempre lanza el error indicado, y
    cuenta cuántas veces se lo llamó (para verificar que la caché evita
    llamados de más)."""

    def __init__(self, error: Exception) -> None:
        self._error = error
        self.llamados = 0

    async def get(self, path: str, params=None):
        self.llamados += 1
        raise self._error


class RelojFalso:
    def __init__(self, inicio: float = 0.0) -> None:
        self._ahora = inicio

    def __call__(self) -> float:
        return self._ahora

    def avanzar(self, segundos: float) -> None:
        self._ahora += segundos


def _error_http(status: int) -> httpx.HTTPStatusError:
    return httpx.HTTPStatusError(
        "error",
        request=httpx.Request("GET", "http://servicio/health/ready"),
        response=httpx.Response(status),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error, esperado",
    [
        (CircuitOpenError(12.0), "circuit_open"),
        (_error_http(503), "not_ready"),
        (httpx.ConnectError("caído"), "unreachable"),
        (httpx.ReadTimeout("lento"), "unreachable"),
    ],
)
async def test_traduce_cada_error_a_un_estado(error, esperado):
    servicio = OrchestratorService()
    servicio._document_client = ClienteFalso(error)

    assert await servicio.check_document_service_health() == esperado


@pytest.mark.asyncio
async def test_segunda_consulta_dentro_del_ttl_no_vuelve_a_llamar_al_cliente():
    reloj = RelojFalso()
    servicio = OrchestratorService()
    cliente_falso = ClienteFalso(httpx.ConnectError("caído"))
    servicio._document_client = cliente_falso
    servicio._health_cache = TTLCache[str](ttl_seconds=2.0, clock=reloj)

    primero = await servicio.check_document_service_health()
    reloj.avanzar(1.0)
    segundo = await servicio.check_document_service_health()

    assert primero == segundo == "unreachable"
    assert cliente_falso.llamados == 1


@pytest.mark.asyncio
async def test_vencido_el_ttl_vuelve_a_consultar_al_document_service():
    reloj = RelojFalso()
    servicio = OrchestratorService()
    cliente_falso = ClienteFalso(httpx.ConnectError("caído"))
    servicio._document_client = cliente_falso
    servicio._health_cache = TTLCache[str](ttl_seconds=2.0, clock=reloj)

    await servicio.check_document_service_health()
    reloj.avanzar(2.0)
    await servicio.check_document_service_health()

    assert cliente_falso.llamados == 2
