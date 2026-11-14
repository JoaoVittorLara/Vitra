import pandas as pd
import pytest

from src.baseline import classificar, classificar_leads


def um_lead(**mudancas) -> dict:
    """Lead sem site, bem avaliado e ativo. Cada teste muda só o que interessa."""
    lead = {
        "lead_id": "L0000000001",
        "empresa": "Empresa Exemplo",
        "categoria": "Padaria",
        "nota": 4.7,
        "avaliacoes": 300,
        "tem_site": False,
        "site_so_rede_social": False,
    }
    return {**lead, **mudancas}


def test_classificar_sem_site_bem_avaliado_e_ativo_e_bom_lead_prioridade_1():
    veredito = classificar(um_lead())

    assert veredito["bom_lead"] is True
    assert veredito["prioridade"] == 1


def test_classificar_com_site_proprio_nao_e_bom_lead():
    veredito = classificar(um_lead(tem_site=True))

    assert veredito["bom_lead"] is False
    assert veredito["prioridade"] == 3


def test_classificar_site_que_e_so_rede_social_conta_como_sem_site_proprio():
    veredito = classificar(um_lead(tem_site=True, site_so_rede_social=True))

    assert veredito["bom_lead"] is True
    assert veredito["prioridade"] == 1


@pytest.mark.parametrize(
    "mudancas",
    [{"avaliacoes": 9}, {"nota": float("nan"), "avaliacoes": 0}],
    ids=["poucas avaliações", "sem nota"],
)
def test_classificar_sem_site_com_pouca_atividade_nao_e_bom_lead(mudancas):
    veredito = classificar(um_lead(**mudancas))

    assert veredito["bom_lead"] is False
    assert veredito["prioridade"] == 3


@pytest.mark.parametrize(
    "mudancas",
    [{"nota": 3.9}, {"avaliacoes": 29}],
    ids=["nota abaixo de 4,0", "menos de 30 avaliações"],
)
def test_classificar_sem_site_com_atividade_moderada_e_prioridade_2(mudancas):
    veredito = classificar(um_lead(**mudancas))

    assert veredito["bom_lead"] is True
    assert veredito["prioridade"] == 2


def test_classificar_nos_limites_exatos_e_prioridade_1():
    veredito = classificar(um_lead(nota=4.0, avaliacoes=30))

    assert veredito["prioridade"] == 1


def test_classificar_sempre_devolve_um_motivo():
    for lead in (um_lead(), um_lead(tem_site=True), um_lead(avaliacoes=0), um_lead(nota=3.5)):
        assert classificar(lead)["motivo"].strip()


def test_classificar_leads_devolve_um_veredito_por_lead():
    leads = pd.DataFrame([um_lead(), um_lead(lead_id="L0000000002", tem_site=True)])

    vereditos = classificar_leads(leads)

    assert list(vereditos.columns) == ["lead_id", "empresa", "categoria", "bom_lead", "prioridade", "motivo"]
    assert vereditos["bom_lead"].tolist() == [True, False]
