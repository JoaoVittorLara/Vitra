"""Baseline: dá um veredito para cada lead com regras simples, sem LLM.

As regras seguem os critérios da tarefa:
  prioridade 1: negócio ativo e bem avaliado, sem site próprio;
  prioridade 2: bom negócio com presença digital fraca ou incompleta;
  prioridade 3: baixa chance, porque já tem boa presença digital ou mostra pouca atividade.
"""

from pathlib import Path

import pandas as pd

from src.load import carregar_gabarito, carregar_leads

NOTA_BOA = 4.0  # nota mínima de um negócio bem avaliado
AVALIACOES_ATIVO = 30  # a partir daqui o negócio mostra movimento
AVALIACOES_MINIMAS = 10  # abaixo disso há pouca atividade


def classificar(lead) -> dict:
    """Recebe um lead do load.py e devolve bom_lead, prioridade e motivo."""
    if lead["tem_site"] and not lead["site_so_rede_social"]:
        return {"bom_lead": False, "prioridade": 3, "motivo": "Já tem site próprio."}

    nota, avaliacoes = lead["nota"], lead["avaliacoes"]
    if pd.isna(nota) or avaliacoes < AVALIACOES_MINIMAS:
        return {"bom_lead": False, "prioridade": 3, "motivo": "Sem site próprio, mas com pouca atividade."}
    if nota >= NOTA_BOA and avaliacoes >= AVALIACOES_ATIVO:
        return {"bom_lead": True, "prioridade": 1, "motivo": "Sem site próprio, bem avaliado e ativo."}
    return {"bom_lead": True, "prioridade": 2, "motivo": "Sem site próprio, com atividade moderada."}


def classificar_leads(leads: pd.DataFrame) -> pd.DataFrame:
    """Devolve um veredito por lead, com lead_id, empresa e categoria."""
    vereditos = pd.DataFrame([classificar(lead) for lead in leads.to_dict("records")], index=leads.index)
    return pd.concat([leads[["lead_id", "empresa", "categoria"]], vereditos], axis=1)


if __name__ == "__main__":
    # Fase 3: executa o baseline no conjunto de teste e salva em results/baseline.csv.
    leads = carregar_leads("data/leads_ficticios.csv")
    do_teste = leads["lead_id"].isin(carregar_gabarito("data/gabarito_teste.csv")["lead_id"])
    vereditos = classificar_leads(leads[do_teste])

    Path("results").mkdir(exist_ok=True)
    vereditos.assign(bom_lead=vereditos["bom_lead"].map({True: "sim", False: "não"})).to_csv(
        "results/baseline.csv", sep=";", index=False, encoding="utf-8-sig"
    )
    print(f"{len(vereditos)} vereditos salvos em results/baseline.csv")
