"""Seleção da quantidade de equipamentos que participam de um ensaio.

A escolha chega de lugares diferentes (formulário do painel, linha de comando,
testes) e com tipos diferentes (texto, inteiro). As instruções ``match``/``case``
tratam cada forma num só lugar e devolvem sempre a mesma coisa: os IDs dos
equipamentos escolhidos, na ordem da lista de disponíveis.

Exige Python 3.10 ou mais novo (o projeto usa 3.12).
"""

MINIMO_EQUIPAMENTOS = 1


class SelecaoInvalida(ValueError):
    """Quantidade de equipamentos fora do aceito."""


def selecionar_equipamentos(quantidade, disponiveis):
    """Devolve uma tupla com os primeiros ``quantidade`` IDs de ``disponiveis``.

    Aceita um inteiro, um texto com dígitos (como vem de um formulário HTML) ou
    ``"todos"``. Qualquer outra coisa, ou um número fora de 1..len(disponiveis),
    levanta ``SelecaoInvalida`` com uma mensagem pronta para o usuário.
    """
    disponiveis = tuple(disponiveis)
    maximo = len(disponiveis)
    faixa = f"Escolha de {MINIMO_EQUIPAMENTOS} a {maximo} equipamento{'s' if maximo != 1 else ''}."
    if maximo < MINIMO_EQUIPAMENTOS:
        raise SelecaoInvalida("Nenhum equipamento disponível para o ensaio.")

    match quantidade:
        case bool():
            # bool é subclasse de int: True não pode virar "1 equipamento".
            raise SelecaoInvalida(faixa)
        case int(n) if MINIMO_EQUIPAMENTOS <= n <= maximo:
            return disponiveis[:n]
        case int():
            raise SelecaoInvalida(faixa)
        case str(texto) if texto.strip().lower() == "todos":
            return disponiveis
        case str(texto) if texto.strip().isascii() and texto.strip().isdigit():
            return selecionar_equipamentos(int(texto.strip()), disponiveis)
        case None | "":
            raise SelecaoInvalida("Informe a quantidade de equipamentos. " + faixa)
        case _:
            raise SelecaoInvalida(faixa)


def intervalo_de_envio(modo):
    """Converte o modo de envio do formulário em segundos entre leituras."""
    match modo:
        case None | "" | "agora":
            return 0.0  # grava todas as leituras de uma vez
        case "tempo-real":
            return 1.0  # uma leitura por segundo, em segundo plano
        case _:
            raise SelecaoInvalida("Escolha o envio: de uma vez ou uma leitura por segundo.")


def selecionar_gateway(escolha, disponiveis):
    """Devolve o ID do gateway (a ESP que repassa as leituras) escolhido.

    Aceita o ID exato de um dos ``disponiveis``. Vazio ou ausente vale o
    primeiro da lista quando só existe um gateway, como no cenário previsto
    (uma ESP para todos os infiltrômetros).
    """
    disponiveis = tuple(disponiveis)
    match escolha:
        case None | "" if len(disponiveis) == 1:
            return disponiveis[0]
        case None | "":
            raise SelecaoInvalida("Escolha o gateway (ESP) que vai enviar os dados.")
        case str(texto) if texto.strip() in disponiveis:
            return texto.strip()
        case _:
            raise SelecaoInvalida("Gateway desconhecido. Escolha um de: " + ", ".join(disponiveis) + ".")
