# Vitra

Qualificador de leads com LLM. O projeto classifica leads exportados pelo Prospecta e mede o resultado contra regras escritas em código e contra um gabarito.

> README em construção. Esta página registra, por enquanto, as versões do prompt e as métricas.

## Versões do prompt

| Versão | Critério | Resultado no conjunto de ajuste (10 leads) |
| --- | --- | --- |
| `v1` | Escrito antes de ouvir o especialista: "sem site próprio e bem avaliado = bom lead". | 6 de 10 |
| `v2` | As 5 regras que o especialista ditou, na ordem em que valem. | 10 de 10 |
| `v3` (final) | As mesmas 5 regras. Muda só a escrita do motivo. | 10 de 10 |

**O que mudou do v1 para o v2 e por quê.** O v1 tratava "já tem site e boa presença digital" como baixa chance. O especialista, que já contatou mais de 150 empresas, julga de outro jeito: o que decide é a chance de o negócio responder e querer visibilidade. As regras dele:

1. Nota abaixo de 4,0, ou sem nota: não vale entrar em contato.
2. Tem rede social: vale a pena.
3. Tem site próprio e outros canais: vale a pena. Os dados não dizem se o site é bom.
4. Só WhatsApp: vale entrar em contato, com chance baixa.
5. Só telefone fixo: não vale.

O v2 também diz que a quantidade de avaliações não decide o veredito. No v1, a LLM chamou de "ativo" um lead com nota 3,8.

**O que mudou do v2 para o v3 e por quê.** O v2 acertava os vereditos, mas escrevia motivos como "Regra 2 aplicada: ... portanto bom_lead true". O v3 pede uma frase natural, para um vendedor ler antes de ligar, sem número de regra e sem nome de campo. As regras são as mesmas.

O prompt foi ajustado só com o conjunto de ajuste. O conjunto de teste rodou duas vezes: uma com o v2 e uma com o v3. As duas deram o mesmo resultado, 20 de 20. O v3 não foi escrito para corrigir erro do teste, porque o v2 não teve erro.

## Métricas no conjunto de teste (20 leads)

| Classificador | Acurácia | Precisão | Recall | Acertos |
| --- | --- | --- | --- | --- |
| Baseline simples ("sem site próprio = bom lead") | 55% | 82% | 56% | 11 de 20 |
| Regras do especialista em código | 100% | 100% | 100% | 20 de 20 |
| Classificador LLM (`openai/gpt-oss-120b`, prompt v3) | 100% | 100% | 100% | 20 de 20 |

As matrizes de confusão e a lista de erros estão em [results/metricas_teste_v3.md](results/metricas_teste_v3.md).

## Como ler este resultado

- **O conhecimento do especialista é o que faz diferença.** O baseline simples erra 9 de 20, quase sempre por descartar quem já tem site.
- **A LLM aplicou as 5 regras sem erro em 20 leads que não viu no ajuste.** Ela recebeu as regras em texto, no prompt.
- **A LLM não superou as regras em código: empatou.** Para um critério que cabe em 5 regras, o código resolve, custa zero e não depende de API.

## Limitações

- **O gabarito segue as mesmas 5 regras.** O especialista escreveu os 30 vereditos. Depois, 10 deles foram revisados para seguir as regras que ele mesmo ditou. Por isso as regras em código acertam 100% por construção. A comparação mede se a LLM aplica o critério tão bem quanto o código, e não se ela julga melhor que uma pessoa.
- **São 30 leads fictícios.** Com tão poucos, um lead muda a acurácia em 5 pontos.
- **Faltam dados que o especialista usa.** O Prospecta não exporta se a rede social teve post recente nem se o site é bom.
- **O gabarito não está no repositório.** Para reproduzir as métricas, escreva `data/gabarito_ajuste.csv` e `data/gabarito_teste.csv` com as colunas `lead_id`, `bom_lead` (`sim` ou `não`), `prioridade` e `motivo`.
- **A prioridade não é medida.** As métricas olham só o campo `bom_lead`.
