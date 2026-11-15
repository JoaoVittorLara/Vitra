"""Testes da API. Nenhum chama a API real da LLM: o classificador é simulado."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import api
from src import llm
from src.llm import Veredito

CSV_FICTICIO = Path(__file__).parent.parent / "data" / "leads_ficticios.csv"
CHAVE_DA_TELA = "chave-digitada-na-tela-0000"


@pytest.fixture
def cliente() -> TestClient:
    return TestClient(api.app)


def enviar(cliente: TestClient, conteudo: bytes, **campos):
    return cliente.post("/classificar", files={"arquivo": ("leads.csv", conteudo, "text/csv")}, data=campos)


def linhas(resposta) -> list[dict]:
    return [json.loads(linha) for linha in resposta.text.splitlines() if linha.strip()]


@pytest.fixture
def llm_simulada(monkeypatch):
    """Troca a LLM por uma resposta fixa e guarda o cliente que a API passou."""
    recebido = {"clientes": []}

    def classificar(lead, cliente=None, *args):
        recebido["clientes"].append(cliente)
        return Veredito(bom_lead=True, prioridade=2, motivo="Motivo simulado.")

    monkeypatch.setattr(llm, "classificar", classificar)
    monkeypatch.setattr(llm, "veio_do_cache", lambda lead: False)
    monkeypatch.setattr(llm, "cliente_com_chave", lambda chave: f"cliente-criado-com:{len(chave)}")
    return recebido


def test_pagina_inicial_e_arquivos_da_tela_sao_servidos(cliente):
    pagina = cliente.get("/")

    assert pagina.status_code == 200
    assert "Vitra" in pagina.text
    assert cliente.get("/style.css").status_code == 200
    assert cliente.get("/app.js").status_code == 200


def test_info_diz_se_ha_chave_sem_revelar_a_chave(cliente, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "chave-secreta-do-env-1234")

    resposta = cliente.get("/api/info")

    assert resposta.json()["chave_no_env"] is True
    assert "chave-secreta" not in resposta.text


def test_exemplo_devolve_os_leads_ficticios(cliente):
    resposta = cliente.get("/api/exemplo")

    assert resposta.status_code == 200
    assert resposta.content == CSV_FICTICIO.read_bytes()


def test_classificar_com_regras_devolve_o_ranking_ordenado(cliente):
    resposta = enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="regras")

    ranking = linhas(resposta)[-1]["ranking"]
    assert resposta.status_code == 200
    assert len(ranking) == 30
    assert [lead["posicao"] for lead in ranking] == list(range(1, 31))
    bons = [lead["bom_lead"] for lead in ranking]
    assert bons == sorted(bons, reverse=True)


def test_classificar_nao_devolve_dados_de_contato(cliente):
    resposta = enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="regras")

    for proibido in ("@", "wa.me", "http", "(12) 3000", "(12) 90000"):
        assert proibido not in resposta.text


def test_classificar_com_llm_avisa_o_progresso_de_cada_lead(cliente, llm_simulada):
    eventos = linhas(enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="llm"))

    progresso, final = eventos[:-1], eventos[-1]
    assert [evento["feitos"] for evento in progresso] == list(range(1, 31))
    assert all(evento["total"] == 30 for evento in progresso)
    assert len(final["ranking"]) == 30
    assert final["ranking"][0]["motivo"] == "Motivo simulado."
    assert "motivo_regras" in final["ranking"][0]  # a tela compara a LLM com as regras


def test_classificar_usa_a_chave_da_tela_e_nunca_a_devolve(cliente, llm_simulada):
    resposta = enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="llm", chave=CHAVE_DA_TELA)

    assert set(llm_simulada["clientes"]) == {f"cliente-criado-com:{len(CHAVE_DA_TELA)}"}
    assert CHAVE_DA_TELA not in resposta.text


def test_classificar_sem_chave_na_tela_usa_a_configuracao_do_env(cliente, llm_simulada):
    enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="llm")

    assert set(llm_simulada["clientes"]) == {None}


def test_classificar_com_csv_de_outro_formato_devolve_400_com_as_colunas(cliente):
    resposta = enviar(cliente, b"nome,telefone\nEmpresa X,123\n", classificador="regras")

    assert resposta.status_code == 400
    assert "Colunas ausentes" in resposta.json()["detail"]
    assert "leads.csv" in resposta.json()["detail"]


def test_classificar_com_arquivo_que_nao_e_texto_devolve_400(cliente):
    resposta = enviar(cliente, bytes([0xFF, 0xFE, 0x00, 0x81]) * 50, classificador="regras")

    assert resposta.status_code == 400


def test_classificar_com_csv_sem_leads_devolve_400(cliente):
    cabecalho = CSV_FICTICIO.read_bytes().splitlines()[0]

    resposta = enviar(cliente, cabecalho, classificador="regras")

    assert resposta.status_code == 400
    assert "nenhum lead" in resposta.json()["detail"]


def test_classificar_recusa_arquivo_acima_do_limite(cliente, monkeypatch):
    monkeypatch.setattr(api, "LIMITE_BYTES", 100)

    resposta = enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="regras")

    assert resposta.status_code == 413


def test_classificar_com_classificador_desconhecido_devolve_422(cliente):
    resposta = enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="outro")

    assert resposta.status_code == 422


@pytest.mark.parametrize(
    ("codigo", "trecho"),
    [(401, "chave foi recusada"), (429, "limite da chave"), (500, "parou")],
    ids=["chave inválida", "limite atingido", "outro erro"],
)
def test_erro_da_llm_vira_mensagem_clara_sem_o_texto_bruto(cliente, monkeypatch, codigo, trecho):
    class ErroDaApi(Exception):
        status_code = codigo

    def falha(lead, cliente=None, *args):
        raise ErroDaApi(f"texto bruto com segredo {CHAVE_DA_TELA}")

    monkeypatch.setattr(llm, "classificar", falha)
    monkeypatch.setattr(llm, "veio_do_cache", lambda lead: False)

    resposta = enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="llm")

    final = linhas(resposta)[-1]
    assert trecho in final["erro"]
    assert final["ranking"] is None
    assert CHAVE_DA_TELA not in resposta.text
