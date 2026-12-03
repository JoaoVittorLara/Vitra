import pandas as pd
import pytest

from src.baseline import classificar, classificar_leads, classificar_regras_do_operador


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


SEM_CANAIS = {
    "tem_whatsapp": False, "tem_email": False, "tem_instagram": False, "tem_facebook": False, "tem_linkedin": False,
}  # fmt: skip


@pytest.mark.parametrize(
    ("mudancas", "bom_lead", "prioridade"),
    [
        ({"nota": 3.9, "tem_instagram": True, "tem_whatsapp": True}, False, 3),
        ({"nota": float("nan"), "tem_instagram": True}, False, 3),
        ({"tem_facebook": True}, True, 2),
        ({"tem_site": True, "site_so_rede_social": True}, True, 2),
        ({"tem_site": True, "tem_whatsapp": True, "tem_email": True}, True, 1),
        ({"tem_site": True, "tem_instagram": True, "tem_whatsapp": True, "tem_email": True}, True, 1),
        ({"tem_whatsapp": True}, True, 3),
        ({}, False, 3),
        ({"nota": 4.0, "tem_linkedin": True}, True, 2),
    ],
    ids=[
        "regra 1: nota abaixo de 4,0 vence os canais",
        "regra 1: sem nota",
        "regra 2: tem rede social",
        "regra 2: site que é só rede social conta como rede",
        "regra 3: site próprio e outros canais",
        "regras 2 e 3: site, rede e 4 canais",
        "regra 4: só WhatsApp",
        "regra 5: só telefone fixo",
        "limite: nota exatamente 4,0 vale",
    ],
)
def test_classificar_regras_do_operador(mudancas, bom_lead, prioridade):
    veredito = classificar_regras_do_operador(um_lead(**{**SEM_CANAIS, **mudancas}))

    assert veredito["bom_lead"] is bom_lead
    assert veredito["prioridade"] == prioridade
    assert veredito["motivo"].strip()


def test_classificar_leads_aceita_outro_conjunto_de_regras():
    leads = pd.DataFrame([um_lead(**SEM_CANAIS), um_lead(**{**SEM_CANAIS, "lead_id": "L0000000002", "tem_whatsapp": True})])

    vereditos = classificar_leads(leads, classificar_regras_do_operador)

    assert vereditos["bom_lead"].tolist() == [False, True]


def test_classificar_leads_devolve_um_veredito_por_lead():
    leads = pd.DataFrame([um_lead(), um_lead(lead_id="L0000000002", tem_site=True)])

    vereditos = classificar_leads(leads)

    assert list(vereditos.columns) == ["lead_id", "empresa", "categoria", "bom_lead", "prioridade", "motivo"]
    assert vereditos["bom_lead"].tolist() == [True, False]


@pytest.mark.parametrize(
    ("mudancas", "motivo_esperado"),
    [
        ({"tem_site": True, "tipo_telefone": ""}, "Tem site próprio, com 1 canal de contato."),
        ({"tem_instagram": True, "tipo_telefone": ""}, "Tem rede social, com 1 canal de contato."),
    ],
    ids=["só site próprio", "só uma rede social"],
)
def test_classificar_regras_do_operador_usa_singular_para_um_canal(mudancas, motivo_esperado):
    veredito = classificar_regras_do_operador(um_lead(**{**SEM_CANAIS, **mudancas}))

    assert veredito["bom_lead"] is True
    assert veredito["prioridade"] == 2
    assert veredito["motivo"] == motivo_esperado
