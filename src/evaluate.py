"""Compara os vereditos do baseline e do classificador LLM com o gabarito.

Mede só a classe bom_lead: acurácia, precisão, recall e matriz de confusão.
"""

import sys
from pathlib import Path

import pandas as pd

from src import baseline, config, llm
from src.load import carregar_gabarito, carregar_leads

RAIZ = Path(__file__).parent.parent


def metricas(gabarito: pd.Series, previsto: pd.Series) -> dict:
    """Calcula as métricas de bom_lead. As duas séries têm True/False, na mesma ordem.

    vp: o gabarito diz sim e o classificador diz sim.   fp: gabarito não, classificador sim.
    fn: o gabarito diz sim e o classificador diz não.   vn: gabarito não, classificador não.
    """
    vp = int((gabarito & previsto).sum())
    fp = int((~gabarito & previsto).sum())
    fn = int((gabarito & ~previsto).sum())
    vn = int((~gabarito & ~previsto).sum())
    return {
        "vp": vp, "fp": fp, "fn": fn, "vn": vn,
        "acuracia": (vp + vn) / (vp + fp + fn + vn),  # de todos os leads, quantos acertou
        "precisao": vp / (vp + fp) if vp + fp else None,  # dos que chamou de bom lead, quantos eram
        "recall": vp / (vp + fn) if vp + fn else None,  # dos bons leads do gabarito, quantos achou
    }  # fmt: skip


def comparar(vereditos: pd.DataFrame, gabarito: pd.DataFrame) -> pd.DataFrame:
    """Junta cada veredito ao gabarito pelo lead_id e marca se acertou.

    Raises:
        ValueError: um lead do gabarito não tem veredito.
    """
    sem_veredito = set(gabarito["lead_id"]) - set(vereditos["lead_id"])
    if sem_veredito:
        raise ValueError(f"Leads do gabarito sem veredito: {', '.join(sorted(sem_veredito))}.")

    do_gabarito = gabarito[["lead_id", "bom_lead", "motivo"]].rename(
        columns={"bom_lead": "bom_lead_gabarito", "motivo": "motivo_gabarito"}
    )
    junto = vereditos.merge(do_gabarito, on="lead_id")
    junto["acertou"] = junto["bom_lead"] == junto["bom_lead_gabarito"]
    return junto


def _pct(valor) -> str:
    return "n/d" if valor is None else f"{valor:.0%}"


def _sim_nao(valor: bool) -> str:
    return "sim" if valor else "não"


def relatorio_md(titulo: str, comparacoes: dict[str, pd.DataFrame]) -> str:
    """Monta o relatório em Markdown. Não inclui o texto que o operador escreveu no gabarito."""
    linhas = [
        f"# {titulo}",
        "",
        "| Classificador | Acurácia | Precisão | Recall | Acertos |",
        "| --- | --- | --- | --- | --- |",
    ]
    for nome, c in comparacoes.items():
        m = metricas(c["bom_lead_gabarito"], c["bom_lead"])
        linhas.append(
            f"| {nome} | {_pct(m['acuracia'])} | {_pct(m['precisao'])} | {_pct(m['recall'])} "
            f"| {int(c['acertou'].sum())} de {len(c)} |"
        )

    for nome, c in comparacoes.items():
        m = metricas(c["bom_lead_gabarito"], c["bom_lead"])
        linhas += [
            "",
            f"## {nome}: matriz de confusão",
            "",
            "| | Classificador: sim | Classificador: não |",
            "| --- | --- | --- |",
            f"| **Gabarito: sim** | {m['vp']} | {m['fn']} |",
            f"| **Gabarito: não** | {m['fp']} | {m['vn']} |",
        ]
        erros = c[~c["acertou"]]
        linhas += ["", f"## {nome}: erros ({len(erros)})", ""]
        if erros.empty:
            linhas.append("Nenhum erro.")
            continue
        linhas += ["| Empresa | Categoria | Gabarito | Classificador | Motivo do classificador |", "| --- | --- | --- | --- | --- |"]
        for e in erros.to_dict("records"):
            linhas.append(
                f"| {e['empresa']} | {e['categoria']} | {_sim_nao(e['bom_lead_gabarito'])} "
                f"| {_sim_nao(e['bom_lead'])} | {e['motivo']} |"
            )
    return "\n".join(linhas) + "\n"


if __name__ == "__main__":
    # Uso: python -m src.evaluate [ajuste|teste] [--final]
    conjunto = sys.argv[1] if len(sys.argv) > 1 else "ajuste"
    if conjunto == "teste" and "--final" not in sys.argv:
        sys.exit(
            "CUIDADO: o conjunto de teste roda uma vez, com a versão final do prompt. "
            "Para confirmar, repita o comando com --final."
        )

    leads = carregar_leads(RAIZ / "data" / "leads_ficticios.csv")
    gabarito = carregar_gabarito(RAIZ / "data" / f"gabarito_{conjunto}.csv")
    parte = leads[leads["lead_id"].isin(gabarito["lead_id"])]
    nome_llm = f"Classificador LLM (prompt {config.VERSAO_PROMPT})"
    comparacoes = {
        "Baseline simples": comparar(baseline.classificar_leads(parte), gabarito),
        "Regras do operador em código": comparar(
            baseline.classificar_leads(parte, baseline.classificar_regras_do_operador), gabarito
        ),
        nome_llm: comparar(llm.classificar_leads(parte), gabarito),
    }

    texto = relatorio_md(f"Métricas no conjunto de {conjunto} ({len(parte)} leads)", comparacoes)
    destino = RAIZ / "results" / f"metricas_{conjunto}_{config.VERSAO_PROMPT}.md"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(texto, encoding="utf-8")
    print(texto)

    # Só no terminal, para a análise dos erros: o motivo que o operador escreveu não vai para o arquivo.
    for nome, c in comparacoes.items():
        for e in c[~c["acertou"]].to_dict("records"):
            print(f"[{nome}] {e['empresa']} | gabarito: {_sim_nao(e['bom_lead_gabarito'])} ({e['motivo_gabarito']})")
    print(f"\nSalvo em {destino.relative_to(RAIZ)}")
