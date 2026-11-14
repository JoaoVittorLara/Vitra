from pathlib import Path

import pandas as pd
import pytest

from src.load import carregar_leads

CSV_FICTICIO = Path(__file__).parent.parent / "data" / "leads_ficticios.csv"


@pytest.fixture(scope="module")
def leads() -> pd.DataFrame:
    return carregar_leads(CSV_FICTICIO)


def lead(leads: pd.DataFrame, empresa: str) -> pd.Series:
    return leads[leads["empresa"] == empresa].iloc[0]


def test_carregar_leads_devolve_os_30_leads_ficticios(leads):
    assert len(leads) == 30
    assert leads["lead_id"].is_unique


def test_carregar_leads_nao_devolve_dados_de_contato(leads):
    """Critério da Fase 1: nenhum telefone, e-mail, link ou anotação sai do load.py."""
    texto = leads.astype(str)
    padrao_de_contato = r"@|wa\.me|https?://|\(\d{2}\)\s*\d{4,5}-\d{4}"

    for coluna in texto.columns:
        assert not texto[coluna].str.contains(padrao_de_contato).any(), coluna

    proibidas = {"telefone", "whatsapp", "email", "site", "endereco", "cep", "anotacoes", "status"}
    assert proibidas.isdisjoint(leads.columns)


def test_carregar_leads_converte_nota_com_virgula_e_avaliacoes(leads):
    aurora = lead(leads, "Padaria Aurora Dourada")

    assert aurora["nota"] == pytest.approx(4.7)
    assert aurora["avaliacoes"] == 312


def test_carregar_leads_trata_nota_e_avaliacoes_vazias(leads):
    baixinho = lead(leads, "Mecânica do Baixinho")

    assert pd.isna(baixinho["nota"])
    assert baixinho["avaliacoes"] == 0


def test_carregar_leads_marca_presenca_digital_sem_guardar_o_contato(leads):
    aurora = lead(leads, "Padaria Aurora Dourada")

    assert not aurora["tem_site"]
    assert aurora["tem_whatsapp"] and aurora["tem_email"] and aurora["tem_instagram"]
    assert not aurora["tem_linkedin"]


def test_carregar_leads_identifica_site_que_e_so_rede_social(leads):
    amigo_fiel = lead(leads, "Pet Shop Amigo Fiel")  # o "site" é um perfil do Instagram
    trigo_e_mel = lead(leads, "Panificadora Trigo e Mel")  # site próprio

    assert amigo_fiel["tem_site"] and amigo_fiel["site_so_rede_social"]
    assert trigo_e_mel["tem_site"] and not trigo_e_mel["site_so_rede_social"]


def test_carregar_leads_com_csv_de_outro_formato_levanta_erro_claro(tmp_path):
    outro = tmp_path / "outro.csv"
    outro.write_text("nome,telefone\nEmpresa X,123\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Colunas ausentes"):
        carregar_leads(outro)


def test_carregar_leads_com_arquivo_inexistente_levanta_erro(tmp_path):
    with pytest.raises(FileNotFoundError):
        carregar_leads(tmp_path / "nao_existe.csv")


def test_carregar_leads_conta_empresa_repetida_uma_vez(tmp_path):
    linhas = CSV_FICTICIO.read_text(encoding="utf-8-sig").splitlines()
    repetido = tmp_path / "repetido.csv"
    repetido.write_text("\n".join([linhas[0], linhas[1], linhas[1]]), encoding="utf-8")

    assert len(carregar_leads(repetido)) == 1
