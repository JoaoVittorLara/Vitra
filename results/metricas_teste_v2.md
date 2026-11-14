# Métricas no conjunto de teste (20 leads)

| Classificador | Acurácia | Precisão | Recall | Acertos |
| --- | --- | --- | --- | --- |
| Baseline simples | 55% | 82% | 56% | 11 de 20 |
| Regras do operador em código | 100% | 100% | 100% | 20 de 20 |
| Classificador LLM (prompt v2) | 100% | 100% | 100% | 20 de 20 |

## Baseline simples: matriz de confusão

| | Classificador: sim | Classificador: não |
| --- | --- | --- |
| **Gabarito: sim** | 9 | 7 |
| **Gabarito: não** | 2 | 2 |

## Baseline simples: erros (9)

| Empresa | Categoria | Gabarito | Classificador | Motivo do classificador |
| --- | --- | --- | --- | --- |
| Panificadora Trigo e Mel | Padaria | sim | não | Já tem site próprio. |
| Padaria do Seu Nico | Padaria | não | sim | Sem site próprio, com atividade moderada. |
| Studio Barber Vila Ema | Barbearia | sim | não | Já tem site próprio. |
| Cantina Nonna Lúcia | Restaurante | sim | não | Já tem site próprio. |
| Academia Corpo em Movimento | Academia | sim | não | Já tem site próprio. |
| Academia Ferro Forte | Academia | não | sim | Sem site próprio, com atividade moderada. |
| Advocacia Moreira e Lacerda | Escritório de advocacia | sim | não | Já tem site próprio. |
| Studio de Beleza Lumière | Salão de beleza | sim | não | Já tem site próprio. |
| Casa do Construtor Vale | Loja de materiais de construção | sim | não | Já tem site próprio. |

## Regras do operador em código: matriz de confusão

| | Classificador: sim | Classificador: não |
| --- | --- | --- |
| **Gabarito: sim** | 16 | 0 |
| **Gabarito: não** | 0 | 4 |

## Regras do operador em código: erros (0)

Nenhum erro.

## Classificador LLM (prompt v2): matriz de confusão

| | Classificador: sim | Classificador: não |
| --- | --- | --- |
| **Gabarito: sim** | 16 | 0 |
| **Gabarito: não** | 0 | 4 |

## Classificador LLM (prompt v2): erros (0)

Nenhum erro.
