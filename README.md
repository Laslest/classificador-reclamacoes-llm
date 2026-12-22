# Classificação de reclamações de clientes com LLM

Classifica avaliações negativas de um e-commerce brasileiro em 6 motivos de reclamação usando o **Gemini com saída estruturada (JSON validado com Pydantic)** e compara o resultado com um **baseline de ML clássico** (TF-IDF + regressão logística), em um conjunto de teste rotulado à mão.

A pergunta do projeto: **um LLM sem treinamento classifica reclamações melhor que um modelo simples treinado com poucos exemplos? A que custo?**

## Resultados

Conjunto de teste: **198 avaliações** rotuladas à mão (64 não recebido, 60 produto errado, 34 defeito, 15 outro, 13 atraso, 12 atendimento), sem sobreposição com o treino do baseline nem com os exemplos do prompt. Modelo: `gemini-3.1-flash-lite`, `temperature=0`.

| Abordagem | Acurácia | F1 macro | Respostas inválidas | Tokens/avaliação |
|---|---|---|---|---|
| Baseline (TF-IDF + regressão logística) | 72,7% | 0,583 | 0% | 0 |
| Gemini zero-shot | 88,9% | 0,865 | 0% | 607 |
| Gemini few-shot (média de 3 seeds: 42, 7, 123) | 89,1% | 0,869 ± 0,014 | 0% | ~1.065 |

**Diferença de F1 macro em relação ao zero-shot** (bootstrap pareado, 1.000 reamostragens dos mesmos itens do teste, IC 95%; `resultados/bootstrap.md`):

| Abordagem | Diferença | IC 95% |
|---|---|---|
| Baseline | −0,282 | [−0,376; −0,186] |
| Few-shot seed 42 | +0,013 | [−0,041; +0,068] |
| Few-shot seed 7 | +0,012 | [−0,016; +0,041] |
| Few-shot seed 123 | −0,012 | [−0,048; +0,017] |

**Conclusões:**
- O LLM supera o baseline com folga, e o intervalo inteiro é positivo. O ganho vem principalmente das categorias raras: `atendimento` acerta 12 de 12 contra 3 de 12 no baseline.
- Few-shot e zero-shot **empatam**: os três intervalos contêm o zero, e a variação entre seeds é maior que a diferença média.
- O few-shot usa **~75% mais tokens** por avaliação. Com qualidade igual, **eu usaria o zero-shot em produção**: mais barato e mais simples.

Latência média variou de 1,9 s a 10,8 s entre as rodadas (detalhes em `resultados/metricas.md`), mas cada rodada foi feita em um horário diferente, com a API sob carga diferente, então **não comparo latência entre abordagens**.

## Análise de erros

O erro mais frequente se repete em todas as rodadas do LLM: reclamações rotuladas como `nao_recebido` classificadas como `atraso` (8 no zero-shot; 7, 6 e 6 nos três seeds do few-shot). O contrário quase não acontece: `atraso` acerta 13 de 13 em todas as rodadas. É um viés sistemático, não ruído.

Li os 8 casos do zero-shot e separei em três grupos:

| Grupo | Casos | Exemplo |
|---|---|---|
| Modelo errou, contra uma regra que está no prompt | 6 | "Tá em atraso. Quando chegar eu faço uma reavaliação" |
| Texto ambíguo | 1 | "Não recebi o produto na data prevista e nem consigo rastrear" |
| Provável erro meu de rotulagem | 1 | "Eu qero meu produto logo, por q essa demora !" |

**Por que acontece.** A regra "entrega *está* atrasada (presente, ainda esperando) → `nao_recebido`" já estava no prompt, e mesmo assim o modelo não a seguiu. As justificativas dele repetem a palavra do texto ("o cliente afirma que o produto está em atraso") e param aí: a palavra "atraso" pesa mais que o tempo verbal. Até um caso explícito como "...garantiu que chegava. Porém não chegou" virou `atraso`.

**Parte da culpa é das minhas regras.** Duas regras se sobrepõem: "demora ou prazo descumprido sem dizer se recebeu → `atraso`" e "está atrasada (presente) → `nao_recebido`". "Está em atraso" se encaixa nas duas. Pela primeira, "por q essa demora" deveria ser `atraso`, então meu rótulo provavelmente está errado. **Não alterei nenhum rótulo do teste depois de ver os resultados**, para não contaminar a avaliação.

**Por que esse erro importa.** `nao_recebido` é pedido em aberto e urgente; `atraso` é caso já encerrado. O erro vai sempre na direção cara: tratar como resolvido um pedido que o cliente ainda não recebeu.

**Outros erros, menos frequentes (zero-shot):**
- `defeito_qualidade` → `produto_errado` (4): itens ou peças faltando e um produto "pirata". Minhas regras separam "peça faltando dentro do produto" (defeito) de "item faltando no pedido" (produto errado) e tratam falsificado como produto errado, então parte desses casos está na fronteira das regras e pode ser erro de rótulo.
- `outro` → `atendimento` (3): pedidos sem motivo, como "Quero meu dinheiro de volta". Pela regra, sem motivo é `outro`; o modelo lê o pedido de reembolso como problema de atendimento.

**O que eu faria a seguir:** trocar as duas regras de entrega por um critério único ("o cliente diz que já tem o produto?"), ou pedir ao modelo um campo "recebeu o produto: sim/não/não diz" e, na dúvida, priorizar como `nao_recebido`. Qualquer mudança seria ajustada no conjunto de **treino**, com o teste rodado uma única vez no final.

**Tentativa de correção (prompt v2).** Troquei as duas regras de entrega por um critério único ("o cliente já está com o produto?") e pedi para o modelo responder essa pergunta antes da categoria. Testei no conjunto de **treino** (297 itens), para não ajustar o prompt olhando o teste. O erro alvo sumiu (não recebido → atraso: 6 → 0), mas o modelo passou a errar para o outro lado (atraso → não recebido: 1 → 11) e confundiu produto errado com não recebido (1 → 6). O F1 macro caiu de 0,857 para 0,809, então **a v2 não foi para o teste**. Aprendizado: a pergunta "já está com o produto?" é ambígua quando o cliente recebeu o produto errado.

## Como funciona

1. **Dados:** avaliações com nota 1 ou 2 do [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Textos com menos de 20 caracteres e duplicados são removidos.
2. **Rotulagem:** amostra rotulada à mão seguindo o [guia de rotulagem](docs/guia_rotulagem.md), com regras de desempate.
3. **Divisão:** 60% treino / 40% teste, estratificada por categoria (`dividir.py`).
4. **LLM:** o Gemini recebe as definições das categorias (zero-shot) ou também exemplos do treino (few-shot), com `temperature=0` e um schema JSON. A saída é validada com Pydantic; respostas inválidas são refeitas até 3 vezes e, se continuarem inválidas, **contam como erro** na avaliação.
5. **Baseline:** TF-IDF (unigramas e bigramas) + regressão logística, treinado só com o conjunto de treino.
6. **Avaliação:** acurácia, F1 macro (peso igual para categorias raras), matriz de confusão, taxa de respostas inválidas, latência e tokens.

## Como rodar

```bash
pip install -e ".[dev]"
cp .env.example .env            # coloque sua GEMINI_API_KEY

python -m reclamacoes.preparar_dados data/olist_order_reviews_dataset.csv --n 500
python -m reclamacoes.rotular data/amostra.csv      # rotulagem manual
python -m reclamacoes.dividir data/amostra.csv
python -m reclamacoes.baseline
python -m reclamacoes.classificar --modo zero-shot
python -m reclamacoes.classificar --modo few-shot
python -m reclamacoes.avaliar

pytest -q                       # testes não chamam a API
```

## Limitações

- **Teste pequeno:** 198 avaliações; as categorias raras têm 12 a 15 exemplos, então o F1 delas oscila bastante (por isso o bootstrap).
- **Uma só pessoa rotulou** e definiu as regras. Parte dos "erros" do modelo pode ser erro ou ambiguidade de rótulo; não medi a concordância com um segundo anotador.
- **Dados de 2016–2018 de um único marketplace**, com textos curtos e sem o histórico da conversa com o cliente.
- **Modelo e versões mudam:** o nome do modelo na API pode apontar para versões diferentes com o tempo; cada previsão grava a `model_version` retornada.
- **Latência não comparável** entre rodadas (horários e carga da API diferentes).
- **Cota gratuita da API:** falhas por limite de uso não contam como erro do modelo; os itens são refeitos ao rodar de novo.

## Estrutura

```
src/reclamacoes/
  categorias.py      categorias e schema da resposta (fonte única de verdade)
  preparar_dados.py  filtra avaliações negativas e sorteia a amostra
  rotular.py         rotulagem manual pelo terminal
  dividir.py         divisão treino/teste estratificada
  classificar.py     chamada ao Gemini com saída estruturada, retentativas e retomada
  baseline.py        TF-IDF + regressão logística
  avaliar.py         métricas, matriz de confusão e arquivo de erros
tests/               testes com o cliente do Gemini simulado
```

## Dados e licença

Os dados são do Brazilian E-Commerce Public Dataset by Olist, publicado no Kaggle sob licença CC BY-NC-SA 4.0. A amostra rotulada neste repositório segue a mesma licença.

## Uso de IA no desenvolvimento

Usei o Claude e o Claude Code para estruturar o projeto, escrever boa parte do código e revisar minha rotulagem contra o guia (ele apontava inconsistências e eu decidia caso a caso). A rotulagem manual das 500 avaliações, as regras de desempate acrescentadas durante a rotulagem, a execução de todos os experimentos e a leitura dos erros foram feitas por mim.
