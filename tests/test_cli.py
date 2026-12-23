from pathlib import Path

import pandas as pd
import pytest

from src import baseline, config, llm
from src.cli import COLUNAS_DE_SAIDA, main, ranquear, ranquear_em_etapas
from src.llm import Veredito
from src.load import carregar_leads

CSV_FICTICIO = Path(__file__).parent.parent / "data" / "leads_ficticios.csv"


@pytest.fixture(scope="module")
def ranking() -> pd.DataFrame:
    return ranquear(carregar_leads(CSV_FICTICIO), "regras")


def test_ranquear_devolve_todos_os_leads_com_veredito_e_motivo(ranking):
    assert len(ranking) == 30
    assert list(ranking.columns) == COLUNAS_DE_SAIDA
    assert ranking["posicao"].tolist() == list(range(1, 31))
    assert ranking["motivo"].str.strip().ne("").all()


def test_ranquear_poe_os_bons_leads_primeiro_e_ordena_por_prioridade(ranking):
    bons = ranking["bom_lead"].tolist()
    assert bons == sorted(bons, reverse=True)  # todos os "sim" antes do primeiro "não"

    prioridades_dos_bons = ranking.loc[ranking["bom_lead"], "prioridade"].tolist()
    assert prioridades_dos_bons == sorted(prioridades_dos_bons)


def test_ranquear_desempata_pelo_numero_de_avaliacoes(ranking):
    for _, grupo in ranking.groupby(["bom_lead", "prioridade"], sort=False):
        assert grupo["avaliacoes"].tolist() == sorted(grupo["avaliacoes"], reverse=True)


def test_ranquear_nao_devolve_dados_de_contato(ranking):
    texto = ranking.astype(str)
    for coluna in texto.columns:
        assert not texto[coluna].str.contains(r"@|wa\.me|https?://|\(\d{2}\)\s*\d{4,5}-\d{4}").any(), coluna


def test_ranquear_com_llm_usa_o_classificador_llm(monkeypatch):
    """Sem API: troca o classificador LLM pelas regras e confere que foi ele o chamado."""
    chamadas = []

    def llm_falsa(leads):
        chamadas.append(len(leads))
        return baseline.classificar_leads(leads, baseline.classificar_regras_do_operador)

    monkeypatch.setattr(llm, "classificar_leads", llm_falsa)

    ranquear(carregar_leads(CSV_FICTICIO), "llm")

    assert chamadas == [30]


def test_main_grava_o_csv_ranqueado(tmp_path, capsys):
    saida = tmp_path / "pasta_nova" / "ranking.csv"

    codigo = main([str(CSV_FICTICIO), "--classificador", "regras", "--saida", str(saida)])

    assert codigo == 0
    gravado = pd.read_csv(saida, sep=";", encoding="utf-8-sig", dtype=str)
    assert len(gravado) == 30
    assert set(gravado["bom_lead"]) == {"sim", "não"}
    assert "30 leads ranqueados" in capsys.readouterr().out


def test_main_com_arquivo_inexistente_avisa_e_devolve_codigo_2(tmp_path, capsys):
    codigo = main([str(tmp_path / "nao_existe.csv"), "--classificador", "regras"])

    assert codigo == 2
    assert "arquivo não encontrado" in capsys.readouterr().err


def test_main_com_csv_de_outro_formato_avisa_e_devolve_codigo_2(tmp_path, capsys):
    outro = tmp_path / "outro.csv"
    outro.write_text("nome,telefone\nEmpresa X,123\n", encoding="utf-8")

    codigo = main([str(outro), "--classificador", "regras"])

    assert codigo == 2
    assert "Colunas ausentes" in capsys.readouterr().err


def test_main_sem_chave_explica_como_rodar_sem_llm(tmp_path, capsys, monkeypatch):
    def sem_chave(leads):
        raise RuntimeError("A variável GROQ_API_KEY está vazia.")

    monkeypatch.setattr(llm, "classificar_leads", sem_chave)

    codigo = main([str(CSV_FICTICIO), "--saida", str(tmp_path / "ranking.csv")])

    assert codigo == 1
    assert "--classificador regras" in capsys.readouterr().err


def test_ranquear_em_etapas_com_regras_inclui_colunas_das_regras():
    leads = carregar_leads(CSV_FICTICIO).head(3)

    etapas = list(ranquear_em_etapas(leads, "regras"))

    assert len(etapas) == 1
    tabela = etapas[0]["ranking"]
    assert len(tabela) == 3
    assert {"bom_lead_regras", "prioridade_regras", "motivo_regras", "do_cache"}.issubset(tabela.columns)
    assert not tabela["do_cache"].any()


def test_ranquear_em_etapas_com_llm_avisa_cache_e_guarda_regras(monkeypatch):
    leads = carregar_leads(CSV_FICTICIO).head(2)
    cache_por_lead = iter([True, False])

    monkeypatch.setattr(llm, "veio_do_cache", lambda lead: next(cache_por_lead))
    monkeypatch.setattr(
        llm,
        "classificar",
        lambda lead, cliente=None: Veredito(
            bom_lead=False,
            prioridade=3,
            tipo_oferta="descartar",
            motivo="Simulado.",
            lacunas=["Nota abaixo de 4,0"],
            gancho_abordagem="",
        ),
    )

    etapas = list(ranquear_em_etapas(leads, "llm"))

    assert [(e["feitos"], e["total"], e["do_cache"]) for e in etapas[:2]] == [
        (1, 2, True),
        (2, 2, False),
    ]
    assert etapas[0]["lead_atual"]["empresa"] == leads.iloc[0]["empresa"]
    assert etapas[0]["lead_atual"]["bom_lead"] is False
    assert etapas[0]["lead_atual"]["prioridade"] == 3
    tabela = etapas[2]["ranking"]
    assert len(tabela) == 2
    assert set(tabela["do_cache"]) == {True, False}
    assert {"bom_lead_regras", "tipo_oferta", "lacunas", "gancho_abordagem"}.issubset(tabela.columns)


def test_main_version_mostra_a_versao_do_vitra(capsys):
    with pytest.raises(SystemExit) as erro:
        main(["--version"])

    assert erro.value.code == 0
    assert f"Vitra {config.VERSAO}" in capsys.readouterr().out
