# Métricas no conjunto de ajuste (10 leads)

| Classificador | Acurácia | Precisão | Recall | Acertos |
| --- | --- | --- | --- | --- |
| Baseline | 50% | 50% | 60% | 5 de 10 |
| Classificador LLM (prompt v1) | 30% | 38% | 60% | 3 de 10 |

## Baseline: matriz de confusão

| | Classificador: sim | Classificador: não |
| --- | --- | --- |
| **Gabarito: sim** | 3 | 2 |
| **Gabarito: não** | 3 | 2 |

## Baseline: erros (5)

| Empresa | Categoria | Gabarito | Classificador | Motivo do classificador |
| --- | --- | --- | --- | --- |
| Patas Felizes Pet Center | Pet shop | sim | não | Já tem site próprio. |
| Clínica Odontológica Sorriso Pleno | Clínica odontológica | sim | não | Já tem site próprio. |
| Barbearia do Tonho | Barbearia | não | sim | Sem site próprio, bem avaliado e ativo. |
| Restaurante Sabor da Serra | Restaurante | não | sim | Sem site próprio, bem avaliado e ativo. |
| Madeireira Pau Brasil | Loja de materiais de construção | não | sim | Sem site próprio, com atividade moderada. |

## Classificador LLM (prompt v1): matriz de confusão

| | Classificador: sim | Classificador: não |
| --- | --- | --- |
| **Gabarito: sim** | 3 | 2 |
| **Gabarito: não** | 5 | 0 |

## Classificador LLM (prompt v1): erros (7)

| Empresa | Categoria | Gabarito | Classificador | Motivo do classificador |
| --- | --- | --- | --- | --- |
| Patas Felizes Pet Center | Pet shop | sim | não | Negócio bem avaliado (nota 4.9) e já possui site próprio e presença em várias redes, reduzindo chance de novo site |
| Clínica Odontológica Sorriso Pleno | Clínica odontológica | sim | não | Já possui site próprio e presença digital completa (site, Instagram, Facebook, LinkedIn) |
| Barbearia do Tonho | Barbearia | não | sim | Negócio ativo com nota 4.6, 51 avaliações e sem site próprio |
| Restaurante Sabor da Serra | Restaurante | não | sim | Negócio bem avaliado (nota 4.4, 980 avaliações) e sem site próprio |
| Auto Center Pistão | Oficina mecânica | não | sim | Negócio bem avaliado (nota 4.1) com site próprio, mas presença digital limitada (sem Instagram, WhatsApp) |
| Escritório Jurídico Alvorada | Escritório de advocacia | não | sim | Não tem site nem presença digital e não possui avaliações, indicando oportunidade de criar um site novo |
| Madeireira Pau Brasil | Loja de materiais de construção | não | sim | Negócio ativo com nota 3.8, sem site próprio e sem presença digital |
