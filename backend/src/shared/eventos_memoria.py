import logging
from collections import defaultdict
from typing import Callable


logger = logging.getLogger(__name__)


class PublicadorEventosMemoria:
    def __init__(self):
        self._consumidores = defaultdict(list)

    def suscribir(self, tipo: type, consumidor: Callable[[object], None]) -> None:
        self._consumidores[tipo].append(consumidor)

    def publicar(self, evento: object) -> None:
        for consumidor in tuple(self._consumidores[type(evento)]):
            try:
                consumidor(evento)
            except Exception:
                logger.exception("Consumidor falló al procesar %s", type(evento).__name__)
