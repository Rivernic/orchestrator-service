"""
Tests de TTLCache: una sola entrada con expiración por tiempo.
"""
from orchestrator_service.clients.cache import TTLCache


class RelojFalso:
    """Reloj controlable a mano, para no depender de sleeps reales en el test."""

    def __init__(self, inicio: float = 0.0) -> None:
        self._ahora = inicio

    def __call__(self) -> float:
        return self._ahora

    def avanzar(self, segundos: float) -> None:
        self._ahora += segundos


def test_get_devuelve_none_cuando_no_se_guardo_nada():
    cache = TTLCache[str](ttl_seconds=5.0)
    assert cache.get() is None


def test_get_devuelve_el_valor_guardado_dentro_del_ttl():
    reloj = RelojFalso()
    cache = TTLCache[str](ttl_seconds=5.0, clock=reloj)

    cache.set("ready")
    reloj.avanzar(4.9)

    assert cache.get() == "ready"


def test_get_devuelve_none_una_vez_vencido_el_ttl():
    reloj = RelojFalso()
    cache = TTLCache[str](ttl_seconds=5.0, clock=reloj)

    cache.set("ready")
    reloj.avanzar(5.0)

    assert cache.get() is None


def test_set_pisa_el_valor_anterior_y_reinicia_el_ttl():
    reloj = RelojFalso()
    cache = TTLCache[str](ttl_seconds=5.0, clock=reloj)

    cache.set("ready")
    reloj.avanzar(3.0)
    cache.set("not_ready")
    reloj.avanzar(3.0)  # 6s desde el primer set, pero solo 3s desde el segundo

    assert cache.get() == "not_ready"


def test_ttl_seconds_negativo_lanza_value_error():
    try:
        TTLCache[str](ttl_seconds=-1.0)
    except ValueError:
        return
    raise AssertionError("se esperaba ValueError")
