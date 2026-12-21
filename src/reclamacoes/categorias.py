"""Categorias de reclamação e o formato (schema) da resposta esperada do LLM.

As definições aqui são a fonte única de verdade: o guia de rotulagem
(docs/guia_rotulagem.md), o prompt e a avaliação usam as mesmas categorias.
"""

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class Categoria(str, Enum):
    ATRASO = "atraso"
    NAO_RECEBIDO = "nao_recebido"
    PRODUTO_ERRADO = "produto_errado"
    DEFEITO_QUALIDADE = "defeito_qualidade"
    ATENDIMENTO = "atendimento"
    OUTRO = "outro"


# Definições curtas usadas no prompt e no guia de rotulagem.
DEFINICOES: dict[Categoria, str] = {
    Categoria.ATRASO: "O produto chegou, mas depois do prazo prometido.",
    Categoria.NAO_RECEBIDO: "O cliente diz que ainda não recebeu o pedido (nenhum item chegou).",
    Categoria.PRODUTO_ERRADO: "Chegou um produto diferente do comprado (modelo, cor, tamanho) ou faltando itens do pedido.",
    Categoria.DEFEITO_QUALIDADE: "O produto chegou com defeito, danificado, quebrado ou com qualidade abaixo do esperado.",
    Categoria.ATENDIMENTO: "A queixa principal é sobre a loja/vendedor: não responde, não resolve troca, reembolso ou cancelamento.",
    Categoria.OUTRO: "Qualquer outra queixa, ou texto sem motivo claro.",
}


# Regras de desempate: as mesmas do guia de rotulagem, para o LLM ser cobrado
# só pelas regras que ele recebeu.
REGRAS_DESEMPATE: list[str] = [
    "Não recebeu e a loja não responde: nao_recebido. Exceção: se o pedido foi cancelado ou a loja avisou que não tem o produto e o cliente não espera mais a entrega: atendimento.",
    "Faltou um item do pedido (comprou 2, veio 1; kit com unidades faltando): produto_errado.",
    "Atrasou e veio com defeito: defeito_qualidade.",
    "Qualidade, material ou acabamento diferente do anúncio: defeito_qualidade; outro modelo, cor ou tamanho: produto_errado.",
    "Produto falsificado ou réplica vendido como original: produto_errado.",
    "Reclama de demora ou prazo descumprido sem dizer se recebeu: atraso. Só é nao_recebido se disser que não chegou.",
    "Faltam peças dentro de um produto: defeito_qualidade.",
    "Produto com problema e a loja não resolve a troca: use a categoria do problema do produto. atendimento só quando a queixa é apenas sobre a loja.",
    "Frete, embalagem, nota fiscal, pagamento ou ter que retirar no correio: outro. Texto sem motivo explícito: outro.",
    "Entrega está atrasada (presente, ainda esperando): nao_recebido; atrasou (passado, sem dizer se chegou): atraso.",
    "Venda sem estoque: se a loja avisou ou cancelou, atendimento; se não avisou e o cliente segue sem o produto, nao_recebido. Produto incompatível com o modelo informado: produto_errado.",
]


class Classificacao(BaseModel):
    """Resposta estruturada que o LLM deve devolver."""

    categoria: Categoria
    justificativa: str = Field(
        description="Uma frase curta citando o trecho do texto que motivou a categoria.",
        max_length=300,
    )


# --- Prompt v2 -------------------------------------------------------------
# As regras 6 e 10 da v1 se sobrepunham ("demora sem dizer se recebeu" x "está
# atrasada no presente"), e o modelo trocava nao_recebido por atraso. A v2 junta
# as duas num critério único e pede para o modelo responder a pergunta antes de
# escolher a categoria. O critério segue o mesmo guia usado na rotulagem.
REGRA_ENTREGA = (
    "Reclamação de entrega ou prazo: decida pela pergunta 'o cliente já está com o produto?'. "
    "Se ainda está esperando (diz que não chegou, que está atrasado ou em atraso agora, "
    "'quando chegar', cobra a entrega): nao_recebido. "
    "Se diz que chegou, ou fala da demora no passado sem dizer que ainda espera: atraso."
)
REGRAS_DESEMPATE_V2: list[str] = [
    regra for i, regra in enumerate(REGRAS_DESEMPATE) if i not in (5, 9)
] + [REGRA_ENTREGA]


class ClassificacaoV2(BaseModel):
    """Como a v1, mas o modelo responde primeiro se o cliente já tem o produto."""

    cliente_ja_tem_produto: Literal["sim", "nao", "nao_diz"] = Field(
        description="O cliente já está com o produto? Responda antes de escolher a categoria.",
    )
    categoria: Categoria
    justificativa: str = Field(
        description="Uma frase curta citando o trecho do texto que motivou a categoria.",
        max_length=300,
    )


PROMPTS = {
    "v1": (REGRAS_DESEMPATE, Classificacao),
    "v2": (REGRAS_DESEMPATE_V2, ClassificacaoV2),
}
