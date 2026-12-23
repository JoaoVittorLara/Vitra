"""Testes do histórico. Usam uma pasta temporária e leads inventados."""

import pytest

from src import historico


@pytest.fixture(autouse=True)
def pasta_temporaria(tmp_path, monkeypatch):
    monkeypatch.setattr(historico, "PASTA", tmp_path / "historico")
    return tmp_path / "historico"


def lead(lead_id, nota=4.5, bom=True, prioridade=1, **extra):
    return {"lead_id": lead_id, "empresa": f"Empresa {lead_id}", "nota": nota, "bom_lead": bom, "prioridade": prioridade, **extra}


def test_salvar_e_abrir_devolvem_a_mesma_analise():
    ranking = [lead("L1"), lead("L2", bom=False, prioridade=3)]

    id_analise = historico.salvar(ranking, "leads.csv", "regras")
    analise = historico.abrir(id_analise)

    assert historico.FORMATO_ID.fullmatch(id_analise)
    assert analise["ranking"] == ranking
    assert analise["arquivo"] == "leads.csv"
    assert analise["classificador"] == "regras"


def test_o_nome_do_arquivo_enviado_nunca_vira_caminho(pasta_temporaria):
    historico.salvar([lead("L1")], "../../fora.csv", "regras")

    gravados = list(pasta_temporaria.iterdir())
    assert len(gravados) == 1
    assert historico.FORMATO_ID.fullmatch(gravados[0].stem)


@pytest.mark.parametrize("id_ruim", ["../x", "nao-existe", "20261115-120000-000000-zzzzzz", "20261115-120000-000000-abcdef"])
def test_abrir_com_id_invalido_ou_ausente_devolve_none(id_ruim):
    assert historico.abrir(id_ruim) is None


def test_painel_com_historico_vazio_devolve_zeros():
    painel = historico.painel()

    assert painel["arquivos"] == 0
    assert painel["empresas"] == 0
    assert painel["nota_media"] is None
    assert painel["ultimas"] == []


def test_painel_conta_cada_empresa_uma_vez_com_o_veredito_mais_recente(monkeypatch):
    # dois arquivos com o lead L1 em comum: a segunda análise muda o veredito dele
    historico.salvar([lead("L1", nota=4.0), lead("L2", nota=5.0, prioridade=2)], "a.csv", "regras")
    historico.salvar([lead("L1", nota=4.0, bom=False), lead("L3", nota=None, bom=False, do_cache=True)], "b.csv", "llm")

    painel = historico.painel()

    assert painel["arquivos"] == 2
    assert painel["empresas"] == 3
    assert painel["com_nota"] == 2
    assert painel["nota_media"] == 4.5  # (4,0 + 5,0) / 2: o lead sem nota não entra na média
    assert painel["bons"] == 1  # só o L2: o L1 virou "descartar" na análise mais recente
    assert (painel["p1"], painel["p2"], painel["p3"]) == (0, 1, 0)
    assert (painel["llm"], painel["regras"]) == (1, 1)
    assert painel["do_cache"] == 1


def test_listar_vem_da_mais_nova_para_a_mais_antiga():
    primeira = historico.salvar([lead("L1")], "a.csv", "regras")
    segunda = historico.salvar([lead("L2")], "b.csv", "regras")

    ids = [item["id"] for item in historico.listar()]

    assert ids == [segunda, primeira]


def test_arquivo_estragado_nao_derruba_o_painel(pasta_temporaria):
    historico.salvar([lead("L1")], "a.csv", "regras")
    (pasta_temporaria / "20990101-000000-000000-abcdef.json").write_text("{ não é json", encoding="utf-8")

    assert historico.painel()["arquivos"] == 1


def test_painel_mostra_no_maximo_cinco_ultimas_analises():
    ids = [historico.salvar([lead(f"L{n}")], f"arq_{n}.csv", "regras") for n in range(6)]

    painel = historico.painel()

    assert painel["arquivos"] == 6
    assert [item["id"] for item in painel["ultimas"]] == list(reversed(ids[1:]))


def test_salvar_guarda_duracao_e_contatos_locais():
    contatos = {"L1": {"whatsapp": "(12) 90000-0101", "site_url": "https://a.example"}}
    id_analise = historico.salvar([lead("L1")], "a.csv", "llm", duracao_segundos=12.46, contatos_locais=contatos)

    analise = historico.abrir(id_analise)
    assert analise["duracao_segundos"] == 12.5
    assert analise["contatos_locais"] == contatos
    assert historico.resumo(analise)["duracao_segundos"] == 12.5


def test_atualizar_status_e_veredito_do_lead():
    id_analise = historico.salvar([lead("L1", motivo="Antigo.")], "a.csv", "llm")

    atualizado = historico.atualizar_status_lead(id_analise, "L1", "contatado")
    assert atualizado["status_comercial"] == "contatado"
    assert historico.abrir(id_analise)["ranking"][0]["status_comercial"] == "contatado"

    with pytest.raises(ValueError):
        historico.atualizar_status_lead(id_analise, "L1", "invalido")

    assert historico.atualizar_status_lead(id_analise, "L999", "respondeu") is None

    regen = historico.atualizar_veredito_lead(id_analise, "L1", {"motivo": "Novo motivo.", "gancho_abordagem": "Olá!"})
    assert regen["motivo"] == "Novo motivo."
    assert regen["gancho_abordagem"] == "Olá!"
    assert regen["do_cache"] is False
