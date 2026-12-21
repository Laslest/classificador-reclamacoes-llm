"""Prompt v2: critério único para entrega e campo 'cliente_ja_tem_produto'."""

from reclamacoes.categorias import REGRA_ENTREGA, REGRAS_DESEMPATE, REGRAS_DESEMPATE_V2
from reclamacoes.classificar import ClassificadorGemini, montar_instrucoes
from test_classificar import ClienteFalso


def test_v2_troca_as_duas_regras_de_entrega_por_uma():
    assert len(REGRAS_DESEMPATE_V2) == len(REGRAS_DESEMPATE) - 1
    instrucoes = montar_instrucoes(REGRAS_DESEMPATE_V2)
    assert REGRA_ENTREGA in instrucoes
    assert "sem dizer se recebeu: atraso" not in instrucoes
    assert "(presente, ainda esperando)" not in instrucoes


def test_v2_grava_se_o_cliente_ja_tem_o_produto():
    resposta = ('{"cliente_ja_tem_produto": "nao", "categoria": "nao_recebido", '
                '"justificativa": "tá em atraso"}')
    r = ClassificadorGemini(ClienteFalso([resposta]), "modelo", prompt="v2").classificar("a1", "tá em atraso")
    assert r.previsto == "nao_recebido"
    assert r.cliente_ja_tem_produto == "nao"


def test_v2_sem_o_campo_novo_e_resposta_invalida():
    resposta = '{"categoria": "atraso", "justificativa": "x"}'
    r = ClassificadorGemini(ClienteFalso([resposta] * 3), "modelo", prompt="v2").classificar("a1", "x")
    assert r.previsto is None and r.respostas_invalidas == 3


def test_v1_continua_igual():
    assert montar_instrucoes() == montar_instrucoes(REGRAS_DESEMPATE)
