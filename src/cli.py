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
):
    """Como ranquear, mas avisa a cada lead. A interface usa para mostrar o progresso.

    Gera um dicionário {"feitos", "total", "do_cache", "lead_atual"} por lead e, por último, {"ranking": tabela}.
    O "lead_atual" traz só campos leves, sem nenhum contato. A tela usa para mostrar os últimos classificados.
    A tabela traz também o veredito das regras (colunas "_regras"), para a tela mostrar onde a LLM diverge.
    cliente: cliente da LLM criado com a chave da tela. Sem ele, vale a chave do .env.
    versao_prompt, temperatura e usar_cache: opções da tela Avançado. Os valores padrão não mudam nada.
    """
    regras = baseline.classificar_leads(leads, baseline.classificar_regras_do_operador)[VEREDITO]
    if classificador == "regras":
        vereditos = regras.assign(do_cache=False)
    else:
        padrao = (versao_prompt is None or versao_prompt == config.VERSAO_PROMPT) and temperatura == 0.0 and usar_cache
        linhas = []
        for feitos, lead in enumerate(leads.to_dict("records"), start=1):
            if padrao:
                do_cache = llm.veio_do_cache(lead)
                veredito = llm.classificar(lead, cliente).model_dump()
            else:
                do_cache = usar_cache and llm.veio_do_cache(lead, versao_prompt=versao_prompt, temperatura=temperatura)
                veredito = llm.classificar(
                    lead, cliente, versao_prompt=versao_prompt, temperatura=temperatura, usar_cache=usar_cache
                ).model_dump()
            linhas.append({"lead_id": lead["lead_id"], **veredito, "do_cache": do_cache})
            nota = None if pd.isna(lead.get("nota")) else float(lead["nota"])
            yield {
                "feitos": feitos,
                "total": len(leads),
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
            }
        vereditos = pd.DataFrame(linhas)

    das_regras = regras.rename(columns={coluna: f"{coluna}_regras" for coluna in VEREDITO[1:]})
    yield {"ranking": _ordenar(leads.merge(vereditos, on="lead_id").merge(das_regras, on="lead_id"))}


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
    # A saída fica ao lado da entrada: o ranking de um CSV real nasce em data/real/, que está fora do Git.
    saida = args.saida or args.csv.with_name(f"{args.csv.stem}_ranqueado.csv")

    try:
        ranking = ranquear(carregar_leads(args.csv), args.classificador)
    except FileNotFoundError:
        print(f"ERRO: arquivo não encontrado: {args.csv}", file=sys.stderr)
        return 2
    except ValueError as erro:  # CSV fora do formato do Prospecta
        print(f"ERRO: {erro}", file=sys.stderr)
        return 2
    except RuntimeError as erro:  # chave ausente no .env
        print(f"ERRO: {erro}\nSem chave, use: --classificador regras", file=sys.stderr)
        return 1

    saida.parent.mkdir(parents=True, exist_ok=True)
    # Mesmo formato do Prospecta (";" e vírgula decimal), para abrir direto no Excel em português.
    ranking.assign(bom_lead=ranking["bom_lead"].map({True: "sim", False: "não"})).to_csv(
        saida, sep=";", decimal=",", index=False, encoding="utf-8-sig"
    )
    print(f"{len(ranking)} leads ranqueados | bons leads: {int(ranking['bom_lead'].sum())} | salvo em {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
