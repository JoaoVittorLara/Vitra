# Métricas no conjunto de ajuste (10 leads)

| Classificador | Acurácia | Precisão | Recall | Acertos |
| --- | --- | --- | --- | --- |
| Baseline simples | 60% | 83% | 62% | 6 de 10 |
| Regras do operador em código | 100% | 100% | 100% | 10 de 10 |
| Classificador LLM (prompt v3) | 100% | 100% | 100% | 10 de 10 |

## Baseline simples: matriz de confusão

| | Classificador: sim | Classificador: não |
| --- | --- | --- |
| **Gabarito: sim** | 5 | 3 |
| **Gabarito: não** | 1 | 1 |

## Baseline simples: erros (4)

| Empresa | Categoria | Gabarito | Classificador | Motivo do classificador |
| --- | --- | --- | --- | --- |
| Patas Felizes Pet Center | Pet shop | sim | não | Já tem site próprio. |
| Clínica Odontológica Sorriso Pleno | Clínica odontológica | sim | não | Já tem site próprio. |
| Auto Center Pistão | Oficina mecânica | sim | não | Já tem site próprio. |
| Madeireira Pau Brasil | Loja de materiais de construção | não | sim | Sem site próprio, com atividade moderada. |

## Regras do operador em código: matriz de confusão

| | Classificador: sim | Classificador: não |
| --- | --- | --- |
| **Gabarito: sim** | 8 | 0 |
| **Gabarito: não** | 0 | 2 |

## Regras do operador em código: erros (0)

Nenhum erro.

## Classificador LLM (prompt v3): matriz de confusão

| | Classificador: sim | Classificador: não |
| --- | --- | --- |
| **Gabarito: sim** | 8 | 0 |
| **Gabarito: não** | 0 | 2 |

## Classificador LLM (prompt v3): erros (0)

Nenhum erro.
