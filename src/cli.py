"""Linha de comando: recebe um CSV do Prospecta e grava um CSV ranqueado, com veredito e motivo.

Uso:
    python -m src.cli data/leads_ficticios.csv
    python -m src.cli data/leads_ficticios.csv --classificador regras --saida results/ranking.csv
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

from src import baseline, config, llm
from src.enriquecimento.camada1_csv import enriquecer_camada1, selecionar_top_triagem
from src.enriquecimento.camada3_profundo import enriquecer_camada3
from src.enriquecimento.pipeline import enriquecer_camada2, lead_saturado
from src.load import carregar_leads

COLUNAS_DE_SAIDA = [
    "posicao", "empresa", "categoria", "bairro", "cidade", "nota", "avaliacoes", "bom_lead", "prioridade", "motivo",
]  # fmt: skip


VEREDITO = ["lead_id", "bom_lead", "prioridade", "motivo"]


def _ordenar(tabela: pd.DataFrame) -> pd.DataFrame:
    """Bons leads primeiro, depois prioridade, depois mais avaliações. Numera a posição."""
    tabela = tabela.sort_values(["bom_lead", "prioridade", "avaliacoes"], ascending=[False, True, False])
    tabela.insert(0, "posicao", range(1, len(tabela) + 1))
    return tabela.reset_index(drop=True)


def _evento_lead(
    feitos: int,
    total: int,
    do_cache: bool,
    lead: dict,
    veredito: dict,
    *,
    economizados_regras: int = 0,
    economizados_saturado: int = 0,
    economizados_triagem: int = 0,
    fase: str = "classificando",
) -> dict:
    nota = None if pd.isna(lead.get("nota")) else float(lead["nota"])
    return {
        "feitos": feitos,
        "total": total,
        "do_cache": do_cache,
        "lead_atual": {
            "lead_id": lead["lead_id"],
            "empresa": lead["empresa"],
            "categoria": lead["categoria"],
            "bairro": lead["bairro"],
            "nota": nota,
            "bom_lead": bool(veredito["bom_lead"]),
            "prioridade": int(veredito["prioridade"]),
        },
        "economizados_regras": economizados_regras,
        "economizados_saturado": economizados_saturado,
        "economizados_triagem": economizados_triagem,
        "fase": fase,
    }


def ranquear(leads: pd.DataFrame, classificador: str = "llm") -> pd.DataFrame:
    """Classifica os leads e devolve o ranking.

    classificador: "llm" usa a LLM (com cache). "regras" usa as regras do operador em código, sem API.
    """
    if classificador == "llm":
        vereditos = llm.classificar_leads(leads)
    else:
        vereditos = baseline.classificar_leads(leads, baseline.classificar_regras_do_operador)
    return _ordenar(leads.merge(vereditos[VEREDITO], on="lead_id"))[COLUNAS_DE_SAIDA]


def ranquear_em_etapas(
    leads: pd.DataFrame,
    classificador: str = "llm",
    cliente=None,
    versao_prompt: str | None = None,
    temperatura: float = 0.0,
    usar_cache: bool = True,
    *,
    contatos_locais: dict[str, dict] | None = None,
    emails_brutos: dict[str, str] | None = None,
    persona: str = "sites_lp",
    usar_prefiltro_regras: bool = False,
    usar_short_circuit_saturado: bool = False,
    usar_html: bool = False,
    usar_pagespeed: bool = False,
    usar_dns: bool = True,
    usar_saude_links: bool = True,
    dispositivo_pagespeed: str = "mobile",
    categorias_pagespeed: tuple[str, ...] | list[str] = ("performance", "seo"),
    chave_pagespeed: str = "",
    tamanho_lote: int = 5,
    limite_triagem_profundo: int | None = None,
    pasta_cache_tecnico: Path | None = None,
    pausa_entre_lotes: float = 2.0,
):
    """Como ranquear, mas avisa a cada lead e integra Camadas 1, 2 e 3 + economia de tokens.

    classificador: "regras" (Rápido), "llm" (Normal) ou "profundo" (Top 60 + Camada 3 + prompt v6).
    """
    leads_enriq = enriquecer_camada1(leads, contatos_locais=contatos_locais, emails_brutos=emails_brutos)
    regras = baseline.classificar_leads(leads_enriq, baseline.classificar_regras_do_operador)[VEREDITO]
    regras_por_id = {row["lead_id"]: row for row in regras.to_dict("records")}
    screenshots_locais: dict[str, str] = {}
    economizados_regras = 0
    economizados_saturado = 0
    economizados_triagem = 0

    if classificador == "regras":
        vereditos = regras.assign(do_cache=False, origem_veredito="regras")
    else:
        eh_profundo = classificador == "profundo"
        versao_efetiva = versao_prompt or ("v6" if eh_profundo else config.VERSAO_PROMPT)
        tam_lote = min(int(tamanho_lote), 3) if eh_profundo else int(tamanho_lote)
        usar_lote = (versao_efetiva in ("v5", "v6")) and tam_lote >= 1 and (eh_profundo or tam_lote > 1)
        padrao_unitario = (
            not eh_profundo
            and versao_efetiva == config.VERSAO_PROMPT
            and temperatura == 0.0
            and usar_cache
            and persona == "sites_lp"
        )

        # Triagem automática Top 60 no Modo Profundo usando o score determinístico da Camada 1.
        limite_top = limite_triagem_profundo if limite_triagem_profundo is not None else (config.LIMITES_MODO.get("profundo") or 60)
        ids_top_profundo: set[str] | None = None
        if eh_profundo:
            elegiveis_mask = [
                (not usar_prefiltro_regras) or bool(regras_por_id[lid]["bom_lead"]) for lid in leads_enriq["lead_id"]
            ]
            elegiveis_df = leads_enriq[elegiveis_mask]
            if len(elegiveis_df) > limite_top:
                ids_top_profundo = selecionar_top_triagem(elegiveis_df, limite=limite_top)

        contatos = contatos_locais or {}
        total = len(leads_enriq)
        feitos = 0
        linhas: list[dict] = []
        fila_lote: list[tuple[dict, dict | None]] = []

        def _flush_lote():
            nonlocal feitos
            if not fila_lote:
                return
            resultados = llm.classificar_lote(
                fila_lote,
                cliente=cliente,
                versao_prompt=versao_efetiva,
                temperatura=temperatura,
                usar_cache=usar_cache,
                persona=persona,
                tamanho_lote=tam_lote,
                pausa_entre_lotes=pausa_entre_lotes,
            )
            eventos = []
            for (lead_item, tec_item), (ver_obj, veio_cache) in zip(fila_lote, resultados, strict=True):
                ver = ver_obj.model_dump()
                feitos += 1
                linhas.append(
                    {
                        "lead_id": lead_item["lead_id"],
                        **ver,
                        "do_cache": veio_cache,
                        "origem_veredito": "profundo" if eh_profundo else "llm",
                        "tecnico": (tec_item or {}).get("resumo_tecnico"),
                    }
                )
                eventos.append(
                    _evento_lead(
                        feitos,
                        total,
                        veio_cache,
                        lead_item,
                        ver,
                        economizados_regras=economizados_regras,
                        economizados_saturado=economizados_saturado,
                        economizados_triagem=economizados_triagem,
                        fase="classificando_profundo" if eh_profundo else "classificando_lote",
                    )
                )
            fila_lote.clear()
            return eventos

        for lead in leads_enriq.to_dict("records"):
            lid = lead["lead_id"]
            regra = regras_por_id[lid]

            # Short-Circuit Nível 1: pré-filtro pelas 5 regras (zero tokens gastos na IA).
            if usar_prefiltro_regras and not regra["bom_lead"]:
                economizados_regras += 1
                feitos += 1
                ver = {
                    "bom_lead": False,
                    "prioridade": 3,
                    "tipo_oferta": "descartar",
                    "motivo": regra["motivo"],
                    "lacunas": [regra["motivo"]],
                    "gancho_abordagem": "",
                }
                linhas.append(
                    {
                        "lead_id": lid,
                        **ver,
                        "do_cache": False,
                        "origem_veredito": "regras_prefiltro",
                        "tecnico": None,
                    }
                )
                yield _evento_lead(
                    feitos,
                    total,
                    False,
                    lead,
                    ver,
                    economizados_regras=economizados_regras,
                    economizados_saturado=economizados_saturado,
                    economizados_triagem=economizados_triagem,
                    fase="prefiltro",
                )
                continue

            # Triagem Top 60 no modo Profundo: excedentes ficam no ranking sem gastar Camada 3 nem IA.
            if ids_top_profundo is not None and lid not in ids_top_profundo:
                economizados_triagem += 1
                feitos += 1
                site_proprio = bool(lead.get("tem_site")) and not bool(lead.get("site_so_rede_social"))
                bom = bool(regra["bom_lead"])
                score = int(lead.get("score_rapido") or 0)
                ver = {
                    "bom_lead": bom,
                    "prioridade": 3,
                    "tipo_oferta": ("melhoria_site" if site_proprio else "site_novo") if bom else "descartar",
                    "motivo": f"Fora da triagem Top {limite_top} do modo Profundo (score {score}/100). {regra['motivo']}",
                    "lacunas": [f"Fora do Top {limite_top} priorizado pela Camada 1"],
                    "gancho_abordagem": "",
                }
                linhas.append(
                    {
                        "lead_id": lid,
                        **ver,
                        "do_cache": False,
                        "origem_veredito": "triagem_fora_top60",
                        "tecnico": None,
                    }
                )
                yield _evento_lead(
                    feitos,
                    total,
                    False,
                    lead,
                    ver,
                    economizados_regras=economizados_regras,
                    economizados_saturado=economizados_saturado,
                    economizados_triagem=economizados_triagem,
                    fase="triagem_top60",
                )
                continue

            # Enriquecimento Web (Camada 2 no Normal; Camada 3 completa no Profundo).
            tec = None
            site_url = (contatos.get(lid) or {}).get("site_url")
            if site_url and (eh_profundo or usar_html or usar_pagespeed):
                if eh_profundo:
                    tec = enriquecer_camada3(
                        lead,
                        site_url,
                        usar_html=usar_html,
                        usar_pagespeed=usar_pagespeed,
                        usar_dns=usar_dns,
                        usar_saude_links=usar_saude_links,
                        dispositivo_pagespeed=dispositivo_pagespeed,
                        categorias_pagespeed=categorias_pagespeed,
                        chave_pagespeed=chave_pagespeed,
                        usar_cache=usar_cache,
                        pasta_cache_tecnico=pasta_cache_tecnico,
                    )
                else:
                    tec = enriquecer_camada2(
                        lead,
                        site_url,
                        usar_html=usar_html,
                        usar_pagespeed=usar_pagespeed,
                        dispositivo_pagespeed=dispositivo_pagespeed,
                        categorias_pagespeed=categorias_pagespeed,
                        chave_pagespeed=chave_pagespeed,
                        usar_cache=usar_cache,
                        pasta_cache_tecnico=pasta_cache_tecnico,
                    )
                if tec.get("screenshot_mobile_b64"):
                    screenshots_locais[lid] = tec["screenshot_mobile_b64"]

            # Short-Circuit Nível 2: lead já muito maduro digitalmente (opcional, ligado por padrão).
            if usar_short_circuit_saturado and lead_saturado(lead, tec):
                economizados_saturado += 1
                feitos += 1
                ver = {
                    "bom_lead": True,
                    "prioridade": 3,
                    "tipo_oferta": "melhoria_site",
                    "motivo": (
                        "Empresa já possui estrutura digital madura (nota alta, SSL ativo, "
                        "rastreamento configurado e agendamento/checkout online). Baixa urgência comercial."
                    ),
                    "lacunas": ["Site já maduro e estruturado", "Prioridade reduzida frente a leads com lacunas claras"],
                    "gancho_abordagem": "",
                }
                linhas.append(
                    {
                        "lead_id": lid,
                        **ver,
                        "do_cache": False,
                        "origem_veredito": "short_circuit_saturado",
                        "tecnico": (tec or {}).get("resumo_tecnico"),
                    }
                )
                yield _evento_lead(
                    feitos,
                    total,
                    False,
                    lead,
                    ver,
                    economizados_regras=economizados_regras,
                    economizados_saturado=economizados_saturado,
                    economizados_triagem=economizados_triagem,
                    fase="saturado",
                )
                continue

            if usar_lote:
                fila_lote.append((lead, tec))
                if len(fila_lote) >= tam_lote:
                    for ev in _flush_lote() or ():
                        yield ev
                continue

            # Caminho unitário (prompts v2/v3/v4 ou tamanho_lote == 1 no Normal).
            fatos_tec = (tec or {}).get("fatos") or None
            if padrao_unitario and not fatos_tec:
                do_cache = llm.veio_do_cache(lead)
                ver = llm.classificar(lead, cliente).model_dump()
            else:
                try:
                    do_cache = usar_cache and llm.veio_do_cache(
                        lead,
                        versao_prompt=versao_efetiva,
                        temperatura=temperatura,
                        persona=persona,
                        fatos_tecnicos=fatos_tec,
                    )
                    ver = llm.classificar(
                        lead,
                        cliente,
                        versao_prompt=versao_efetiva,
                        temperatura=temperatura,
                        usar_cache=usar_cache,
                        persona=persona,
                        tecnico=tec,
                    ).model_dump()
                except TypeError:
                    do_cache = usar_cache and llm.veio_do_cache(lead)
                    ver = llm.classificar(lead, cliente).model_dump()

            feitos += 1
            linhas.append(
                {
                    "lead_id": lid,
                    **ver,
                    "do_cache": do_cache,
                    "origem_veredito": "llm",
                    "tecnico": (tec or {}).get("resumo_tecnico"),
                }
            )
            yield _evento_lead(
                feitos,
                total,
                do_cache,
                lead,
                ver,
                economizados_regras=economizados_regras,
                economizados_saturado=economizados_saturado,
                economizados_triagem=economizados_triagem,
                fase="classificando",
            )

        for ev in _flush_lote() or ():
            yield ev

        vereditos = pd.DataFrame(linhas)

    das_regras = regras.rename(columns={coluna: f"{coluna}_regras" for coluna in VEREDITO[1:]})
    ranking_final = _ordenar(leads_enriq.merge(vereditos, on="lead_id").merge(das_regras, on="lead_id"))
    yield {
        "ranking": ranking_final,
        "screenshots_locais": screenshots_locais,
        "economizados_regras": economizados_regras,
        "economizados_saturado": economizados_saturado,
        "economizados_triagem": economizados_triagem,
    }


def main(argumentos=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.cli", description="Ranqueia os leads de um CSV do Prospecta.")
    parser.add_argument("-V", "--version", action="version", version=f"Vitra {config.VERSAO}")
    parser.add_argument("csv", type=Path, help="caminho do CSV exportado pelo Prospecta")
    parser.add_argument(
        "--classificador", choices=["llm", "regras"], default="llm",
        help="llm: usa a LLM e precisa da chave no .env. regras: usa as regras em código, sem API. Padrão: llm",
    )  # fmt: skip
    parser.add_argument("--saida", type=Path, help="arquivo de saída. Padrão: <csv>_ranqueado.csv, na pasta do CSV")
    args = parser.parse_args(argumentos)
    saida = args.saida or args.csv.with_name(f"{args.csv.stem}_ranqueado.csv")

    try:
        ranking = ranquear(carregar_leads(args.csv), args.classificador)
    except FileNotFoundError:
        print(f"ERRO: arquivo não encontrado: {args.csv}", file=sys.stderr)
        return 2
    except ValueError as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 2
    except RuntimeError as erro:
        print(f"ERRO: {erro}\nSem chave, use: --classificador regras", file=sys.stderr)
        return 1

    saida.parent.mkdir(parents=True, exist_ok=True)
    ranking.assign(bom_lead=ranking["bom_lead"].map({True: "sim", False: "não"})).to_csv(
        saida, sep=";", decimal=",", index=False, encoding="utf-8-sig"
    )
    print(f"{len(ranking)} leads ranqueados | bons leads: {int(ranking['bom_lead'].sum())} | salvo em {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
