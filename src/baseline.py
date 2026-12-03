"""Baseline: dá um veredito para cada lead com regras, sem LLM.

Há dois conjuntos de regras:
  classificar: o baseline simples, escrito antes de ouvir o especialista ("sem site próprio = bom lead").
  classificar_regras_do_operador: as regras que o operador ditou, as mesmas do prompt v2.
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


def classificar_regras_do_operador(lead) -> dict:
    """As regras que o operador ditou, da experiência dele em prospecção, na ordem em que valem.

    São as mesmas regras do prompt v2. Servem para comparar: o critério do especialista
    escrito em código contra o mesmo critério entregue à LLM em texto.
    """
    site_proprio = lead["tem_site"] and not lead["site_so_rede_social"]
    instagram = lead["tem_instagram"] or lead["site_so_rede_social"]
    rede_social = instagram or lead["tem_facebook"] or lead["tem_linkedin"]
    canais = sum(
        map(bool, [site_proprio, lead["tem_whatsapp"], lead["tem_email"], instagram, lead["tem_facebook"], lead["tem_linkedin"]])
    )

    if pd.isna(lead["nota"]) or lead["nota"] < NOTA_BOA:
        return {"bom_lead": False, "prioridade": 3, "motivo": "Nota abaixo de 4,0 ou sem nota."}
    if rede_social or site_proprio:
        origem = "Tem rede social" if rede_social else ("Tem site próprio e outros canais" if canais > 1 else "Tem site próprio")
        rotulo_canal = "canal" if canais == 1 else "canais"
        return {"bom_lead": True, "prioridade": 1 if canais >= 3 else 2, "motivo": f"{origem}, com {canais} {rotulo_canal} de contato."}
    if lead["tem_whatsapp"]:
        return {"bom_lead": True, "prioridade": 3, "motivo": "Só WhatsApp: vale entrar em contato, com chance baixa."}
    return {"bom_lead": False, "prioridade": 3, "motivo": "Sem WhatsApp, sem rede social e sem site próprio."}


def classificar_leads(leads: pd.DataFrame, regra=classificar) -> pd.DataFrame:
    """Devolve um veredito por lead, com lead_id, empresa e categoria. `regra` escolhe o conjunto de regras."""
    vereditos = pd.DataFrame([regra(lead) for lead in leads.to_dict("records")], index=leads.index)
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
