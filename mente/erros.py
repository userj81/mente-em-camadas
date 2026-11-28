class ErroMente(Exception):
    """Erro base do projeto."""


class JevIndisponivel(ErroMente):
    """O endpoint do Jev não respondeu no formato esperado (o caminho é alpha e pode mudar)."""


class ErroTransporte(ErroMente):
    """Falha de rede ou resposta HTTP de erro."""


class TetoExcedido(ErroMente):
    """O gasto acumulado atingiu o teto configurado; nenhuma chamada nova é feita."""
