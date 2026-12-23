from pathlib import Path

import pandas as pd
import pytest

from src.load import carregar_gabarito, carregar_leads, extrair_contatos_locais, inspecionar_csv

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


def test_carregar_leads_calcula_sinais_derivados_para_a_llm(leads):
    aurora = lead(leads, "Padaria Aurora Dourada")
    trigo_e_mel = lead(leads, "Panificadora Trigo e Mel")
    baixinho = lead(leads, "Mecânica do Baixinho")

    assert aurora["qtd_canais"] == 4
    assert aurora["faixa_avaliacoes"] == "alta"
    assert aurora["perfil_presenca"] == "redes_sem_site"
    assert trigo_e_mel["faixa_avaliacoes"] == "muito_alta"
    assert trigo_e_mel["perfil_presenca"] == "site_proprio"
    assert baixinho["faixa_avaliacoes"] == "sem_avaliacoes"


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


@pytest.mark.parametrize(
    "site",
    ["https://api.whatsapp.com/send?phone=5512900000199", "  HTTPS://INSTAGRAM.COM/exemplo  "],
    ids=["whatsapp.com", "instagram em maiúsculas com espaços"],
)
def test_carregar_leads_identifica_whatsapp_e_maiusculas_no_site(tmp_path, site):
    cabecalho = CSV_FICTICIO.read_text(encoding="utf-8-sig").splitlines()[0]
    linha = f"Empresa Teste;Pet shop;(12) 3000-0199;fixo;;;contato@teste.example;{site};;;;Rua Exemplo, 10;Centro;Cidade;SP;12000-000;4,5;20;;;"
    arquivo = tmp_path / "site_rede.csv"
    arquivo.write_text(f"{cabecalho}\n{linha}\n", encoding="utf-8-sig")

    carregado = carregar_leads(arquivo).iloc[0]

    assert carregado["tem_site"] and carregado["site_so_rede_social"]


def test_carregar_leads_aceita_nota_inteira_e_tipo_de_telefone_vazio(tmp_path):
    cabecalho = CSV_FICTICIO.read_text(encoding="utf-8-sig").splitlines()[0]
    linha = "Empresa Sem Tipo;Pet shop;;;;;contato@teste.example;https://teste.example;;;;Rua Exemplo, 20;Centro;Cidade;SP;12000-000;5;12;;;"
    arquivo = tmp_path / "nota_inteira.csv"
    arquivo.write_text(f"{cabecalho}\n{linha}\n", encoding="utf-8-sig")

    carregado = carregar_leads(arquivo).iloc[0]

    assert carregado["nota"] == pytest.approx(5.0)
    assert carregado["tipo_telefone"] == ""


# Os testes do gabarito usam arquivos inventados: o gabarito real fica fora do repositório.
CABECALHO_GABARITO = "lead_id;empresa;bom_lead;prioridade;motivo"


def test_carregar_gabarito_converte_sim_e_nao(tmp_path):
    arquivo = tmp_path / "gabarito.csv"
    arquivo.write_text(
        f"{CABECALHO_GABARITO}\nL01;Empresa A;sim;alta;Motivo A\nL02;Empresa B;Não;baixa;Motivo B\n",
        encoding="utf-8-sig",
    )

    gabarito = carregar_gabarito(arquivo)

    assert gabarito["bom_lead"].tolist() == [True, False]
    assert gabarito["prioridade"].tolist() == ["alta", "baixa"]
    assert list(gabarito.columns) == ["lead_id", "bom_lead", "prioridade", "motivo"]


def test_carregar_gabarito_ignora_linhas_e_colunas_vazias_do_excel(tmp_path):
    arquivo = tmp_path / "gabarito.csv"
    arquivo.write_text(
        f"{CABECALHO_GABARITO};;;\nL01;Empresa A;sim;1;Motivo A;;;\n;;;;;;;\n;;;;B;;;\n",
        encoding="utf-8-sig",
    )

    gabarito = carregar_gabarito(arquivo)

    assert gabarito["lead_id"].tolist() == ["L01"]


def test_carregar_gabarito_com_bom_lead_invalido_aponta_o_lead(tmp_path):
    arquivo = tmp_path / "gabarito.csv"
    arquivo.write_text(f"{CABECALHO_GABARITO}\nL01;Empresa A;talvez;1;Motivo\n", encoding="utf-8-sig")

    with pytest.raises(ValueError, match="L01"):
        carregar_gabarito(arquivo)


def test_carregar_gabarito_sem_coluna_de_veredito_levanta_erro(tmp_path):
    arquivo = tmp_path / "gabarito.csv"
    arquivo.write_text("lead_id;empresa\nL01;Empresa A\n", encoding="utf-8-sig")

    with pytest.raises(ValueError, match="bom_lead"):
        carregar_gabarito(arquivo)


def test_inspecionar_csv_conta_linhas_sem_nome_duplicados_e_sites(tmp_path):
    linhas = CSV_FICTICIO.read_text(encoding="utf-8-sig").splitlines()
    sem_nome = ";Padaria;;;;;;;;;;Rua X, 1;Centro;Cidade;SP;12000-000;4,5;10;;;"
    arquivo = tmp_path / "avisos.csv"
    arquivo.write_text("\n".join([linhas[0], linhas[1], linhas[1], linhas[2], sem_nome]), encoding="utf-8-sig")

    resumo = inspecionar_csv(arquivo)

    assert resumo["total_linhas"] == 4
    assert resumo["sem_nome"] == 1
    assert resumo["duplicados"] == 1
    assert resumo["leads_validos"] == 2
    assert resumo["com_site"] == 1
    assert resumo["sem_site"] == 1
    assert len(resumo["avisos"]) == 2
    assert len(carregar_leads(arquivo)) == 2


def test_extrair_contatos_locais_separa_contatos_sem_alterar_carregar_leads(leads):
    contatos = extrair_contatos_locais(CSV_FICTICIO)
    trigo = lead(leads, "Panificadora Trigo e Mel")
    amigo = lead(leads, "Pet Shop Amigo Fiel")

    assert contatos[trigo["lead_id"]]["whatsapp"] == "(12) 90000-0102"
    assert contatos[trigo["lead_id"]]["link_whatsapp"] == "https://wa.me/5512900000102"
    assert contatos[trigo["lead_id"]]["site_url"] == "https://trigoemel.example"
    assert "maps.google.com" in contatos[trigo["lead_id"]]["google_maps_url"]
    assert "site_url" not in contatos[amigo["lead_id"]]  # site é só Instagram
