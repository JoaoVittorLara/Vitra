# Métricas no conjunto de ajuste (10 leads)

| Classificador | Acurácia | Precisão | Recall | Acertos |
| --- | --- | --- | --- | --- |
| Baseline simples | 60% | 83% | 62% | 6 de 10 |
| Regras do operador em código | 100% | 100% | 100% | 10 de 10 |
| Classificador LLM (prompt v1) | 60% | 75% | 75% | 6 de 10 |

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

## Classificador LLM (prompt v1): matriz de confusão

| | Classificador: sim | Classificador: não |
| --- | --- | --- |
| **Gabarito: sim** | 6 | 2 |
| **Gabarito: não** | 2 | 0 |

## Classificador LLM (prompt v1): erros (4)

| Empresa | Categoria | Gabarito | Classificador | Motivo do classificador |
| --- | --- | --- | --- | --- |
| Patas Felizes Pet Center | Pet shop | sim | não | Negócio bem avaliado (nota 4.9) e já possui site próprio e presença em várias redes, reduzindo chance de novo site |
| Clínica Odontológica Sorriso Pleno | Clínica odontológica | sim | não | Já possui site próprio e presença digital completa (site, Instagram, Facebook, LinkedIn) |
| Escritório Jurídico Alvorada | Escritório de advocacia | não | sim | Não tem site nem presença digital e não possui avaliações, indicando oportunidade de criar um site novo |
| Madeireira Pau Brasil | Loja de materiais de construção | não | sim | Negócio ativo com nota 3.8, sem site próprio e sem presença digital |
