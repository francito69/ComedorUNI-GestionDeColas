from .modules.oferta.menu.adaptadores.http import instalar_menu
from .modules.oferta.menu.domain.eventos import MenuConsultado
from .modules.seguimiento.consultas_menu import HistorialConsultasMenu
from .shared.eventos_memoria import PublicadorEventosMemoria


def configurar_menu(app):
    publicador = PublicadorEventosMemoria()
    historial = HistorialConsultasMenu()
    publicador.suscribir(MenuConsultado, lambda evento: historial.registrar(
        evento.fecha, evento.consultado_en))
    app.state.historial_consultas_menu = historial
    instalar_menu(app, publicador)
