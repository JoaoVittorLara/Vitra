# Créditos e atribuição

Esta página lista quem fez o quê no Vitra e as licenças dos componentes de terceiros.

## Autor

O Vitra é feito por [JoaoVittorLara](https://github.com/JoaoVittorLara). O autor definiu o critério de qualificação, escreveu o gabarito e tomou as decisões do projeto.

## Fonte dos dados: o Prospecta

O Vitra lê o CSV que o Prospecta exporta. O Prospecta tem três camadas, todas sob licença MIT:

| Camada | Autor | Repositório |
| --- | --- | --- |
| Painel em português (Prospecta) | herbertcarnaubadesouza | [google-maps-claude-kit-sales](https://github.com/herbertcarnaubadesouza/google-maps-claude-kit-sales) |
| Kit em que o painel se baseia | Mahan (Mahanaicoach) | [google-maps-scraper-kit](https://github.com/Mahanaicoach/google-maps-scraper-kit) |
| Motor de coleta do Google Maps | Georgios Komninos (gosom) | [google-maps-scraper](https://github.com/gosom/google-maps-scraper) |

O Vitra não usa código desses projetos. Ele só lê o arquivo CSV que o painel exporta. Por isso este repositório não reproduz as licenças deles. Os créditos existem por cortesia e para deixar a origem dos dados clara.

## Modelo e serviço

- **Serviço:** [Groq](https://console.groq.com), que executa o modelo.
- **Modelo:** `openai/gpt-oss-120b`, da OpenAI, sob licença Apache 2.0.

## Bibliotecas

| Biblioteca | Licença |
| --- | --- |
| [pandas](https://pandas.pydata.org) | BSD-3-Clause |
| [pydantic](https://docs.pydantic.dev) | MIT |
| [python-dotenv](https://github.com/theskumar/python-dotenv) | BSD-3-Clause |
| [groq](https://pypi.org/project/groq/) | Apache-2.0 |
| [dnspython](https://www.dnspython.org) | ISC |
| [pytest](https://docs.pytest.org) | MIT |

As licenças vêm dos metadados dos pacotes instalados. As dependências dessas bibliotecas estão em `requirements.txt`.

### Interface web

| Biblioteca | Licença |
| --- | --- |
| [FastAPI](https://fastapi.tiangolo.com) | MIT |
| [Starlette](https://www.starlette.io) (usada pelo FastAPI) | BSD-3-Clause |
| [uvicorn](https://www.uvicorn.org) | BSD-3-Clause |
| [python-multipart](https://pypi.org/project/python-multipart/) | Apache-2.0 |

As licenças vêm dos metadados dos pacotes instalados. A tela em si usa HTML, CSS e JavaScript puros, sem framework e sem build, com apenas o seletor de datas Flatpickr hospedado localmente.

| Item | Origem | Licença |
| --- | --- | --- |
| Seletor de datas em intervalo | [Flatpickr](https://flatpickr.js.org) `4.6.13` (`flatpickr.min.js`, `pt.min.js` e `flatpickr.min.css`), hospedado localmente em `web/assets/vendor/flatpickr/` | MIT |
| Ícones do menu e dos botões | [Lucide](https://lucide.dev), pacote `lucide-static` 1.61.0, copiados para `web/assets/icones.svg` | ISC |
| Tempos, curvas e receitas das animações (menu, troca de tela, dropdowns, acordeões e números do dashboard) | Adaptados de [transitions.dev](https://transitions.dev), de Jakub Antalik | Uso pessoal e comercial permitido; a biblioteca não pode ser redistribuída como kit |
| Card dropdown expansível do painel Avançado | Adaptado de [Uiverse.io / ilkhoeri](https://uiverse.io/ilkhoeri/curvy-newt-49) (`curvy-newt-49`) | MIT |

## Fontes e logo

| Item | Origem | Licença |
| --- | --- | --- |
| Inter | [Google Fonts](https://fonts.google.com/specimen/Inter), de Rasmus Andersson | SIL Open Font License 1.1 |
| Plus Jakarta Sans | [Google Fonts](https://fonts.google.com/specimen/Plus+Jakarta+Sans), de Tokotype | SIL Open Font License 1.1 |
| Newsreader | [Google Fonts](https://fonts.google.com/specimen/Newsreader), de Production Type | SIL Open Font License 1.1 |
| JetBrains Mono | [Google Fonts](https://fonts.google.com/specimen/JetBrains+Mono), de JetBrains | SIL Open Font License 1.1 |
| Logo e direção visual do Vitra | Fornecidos pelo autor do projeto | Definida pelo autor |

As fontes não ficam no repositório. A tela as carrega do Google Fonts ao abrir. A licença de cada uma foi conferida no repositório oficial dela.

## Selos

Os selos do README vêm do serviço [shields.io](https://shields.io).

## Ferramentas de desenvolvimento

O código foi escrito com o [Claude Code](https://claude.com/claude-code), da Anthropic, sob a direção do autor. A linha `Co-Authored-By` dos commits registra esse uso.
