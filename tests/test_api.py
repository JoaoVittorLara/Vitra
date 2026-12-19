"""Testes da API. Nenhum chama a API real da LLM: o classificador é simulado."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import api
from src import config, historico, llm
from src.llm import Veredito

CSV_FICTICIO = Path(__file__).parent.parent / "data" / "leads_ficticios.csv"
CHAVE_DA_TELA = "chave-digitada-na-tela-0000"


@pytest.fixture(autouse=True)
def historico_temporario(tmp_path, monkeypatch):
    """Toda análise feita nos testes vai para uma pasta temporária, nunca para historico/."""
    monkeypatch.setattr(historico, "PASTA", tmp_path / "historico")
    return tmp_path / "historico"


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
        return Veredito(
            bom_lead=True,
            prioridade=2,
            tipo_oferta="site_novo",
            motivo="Motivo simulado.",
            lacunas=["Sem site próprio"],
            gancho_abordagem="Olá, vi que a empresa tem boa avaliação no Google.",
        )

    monkeypatch.setattr(llm, "classificar", classificar)
    monkeypatch.setattr(llm, "veio_do_cache", lambda lead: False)
    monkeypatch.setattr(llm, "cliente_com_chave", lambda chave: f"cliente-criado-com:{len(chave)}")
    return recebido


def test_pagina_inicial_e_arquivos_da_tela_sao_servidos(cliente):
    pagina = cliente.get("/")
    estilo = cliente.get("/style.css")
    script = cliente.get("/app.js")
    icones = cliente.get("/assets/icones.svg")

    assert pagina.status_code == 200
    assert "<title>Vitra | Qualificador de leads</title>" in pagina.text
    assert "Vitra —" not in pagina.text
    assert 'href="assets/favicon.png' in pagina.text
    assert 'id="nota-tempo"' in pagina.text
    assert 'id="aviso-escopo"' in pagina.text
    assert 'id="aviso-exemplo"' in pagina.text
    assert 'id="aviso-sem-chave"' in pagina.text
    assert 'id="tela-dicas"' in pagina.text
    assert 'id="cancelar-classificacao"' in pagina.text
    assert 'id="btn-filtrar"' in pagina.text
    assert 'id="filtros-painel"' in pagina.text
    assert 'id="btn-limpar-filtros"' in pagina.text
    assert 'id="btn-aplicar-filtros"' in pagina.text
    assert 'id="btn-filtrar-data"' in pagina.text
    assert 'id="hist-data-painel"' in pagina.text
    assert 'id="btn-limpar-data"' in pagina.text
    assert 'id="btn-aplicar-data"' in pagina.text
    assert 'data-fechar-aviso="ia"' in pagina.text
    assert pagina.text.index('href="#/analisados"') < pagina.text.index('href="#/dicas"') < pagina.text.index('href="#/config"')
    assert 'https://console.groq.com/keys' in pagina.text
    assert 'rel="noopener noreferrer"' in pagina.text
    assert 'data-divisor="side"' in pagina.text
    assert 'data-divisor="det"' in pagina.text
    assert "no-store" in pagina.headers.get("cache-control", "")
    assert "etag" not in pagina.headers
    assert "last-modified" not in pagina.headers
    assert estilo.status_code == 200
    assert "no-store" in estilo.headers.get("cache-control", "")
    assert "etag" not in estilo.headers
    assert "color-scheme: dark" in estilo.text
    assert "::-webkit-scrollbar" in estilo.text
    assert "@supports (-moz-appearance: none)" in estilo.text
    assert "not selector(::-webkit-scrollbar)" not in estilo.text
    assert cliente.get("/vitra-tokens.css").status_code == 200
    assert script.status_code == 200
    assert "no-store" in script.headers.get("cache-control", "")
    assert "etag" not in script.headers
    assert icones.status_code == 200
    assert "no-store" in icones.headers.get("cache-control", "")
    assert "etag" not in icones.headers
    assert "<symbol" in icones.text
    assert 'id="i-lightbulb"' in icones.text
    assert 'id="i-filter"' in icones.text
    assert 'id="i-chevron-down"' in icones.text
    assert 'id="i-x"' in icones.text
    assert 'id="i-calendar"' in icones.text
    for rota in (
        "/assets/vendor/flatpickr/flatpickr.min.js",
        "/assets/vendor/flatpickr/pt.min.js",
        "/assets/vendor/flatpickr/flatpickr.min.css",
    ):
        fp = cliente.get(rota)
        assert fp.status_code == 200
        assert len(fp.content) > 500
    for rota in ("/assets/favicon.png", "/favicon.ico"):
        fav = cliente.get(rota)
        assert fav.status_code == 200
        assert fav.content.startswith(b"\x89PNG")


def test_info_diz_se_ha_chave_sem_revelar_a_chave(cliente, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "chave-secreta-do-env-1234")

    resposta = cliente.get("/api/info")

    assert resposta.json()["chave_no_env"] is True
    assert resposta.json()["versao"] == config.VERSAO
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
    assert final["ranking"][0]["tipo_oferta"] == "site_novo"
    assert final["ranking"][0]["lacunas"] == ["Sem site próprio"]
    assert final["ranking"][0]["gancho_abordagem"].startswith("Olá")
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


def test_classificar_grava_a_analise_no_historico(cliente, historico_temporario):
    final = linhas(enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="regras"))[-1]

    analise = cliente.get(f"/api/historico/{final['historico_id']}").json()
    assert len(list(historico_temporario.iterdir())) == 1
    assert analise["arquivo"] == "leads.csv"
    assert analise["classificador"] == "regras"
    assert analise["ranking"] == final["ranking"]


def test_historico_nunca_grava_a_chave_da_tela(cliente, llm_simulada, historico_temporario):
    enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="llm", chave=CHAVE_DA_TELA)

    (gravado,) = historico_temporario.iterdir()
    texto = gravado.read_text(encoding="utf-8")
    assert CHAVE_DA_TELA not in texto
    assert '"versao_prompt"' in texto


def test_falha_ao_gravar_o_historico_nao_perde_o_ranking(cliente, monkeypatch):
    def disco_cheio(*args, **kwargs):
        raise OSError("disco cheio")

    monkeypatch.setattr(historico, "salvar", disco_cheio)

    final = linhas(enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="regras"))[-1]

    assert len(final["ranking"]) == 30
    assert final["historico_id"] is None


def test_painel_e_lista_somam_as_analises_gravadas(cliente):
    enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="regras")
    enviar(cliente, CSV_FICTICIO.read_bytes(), classificador="regras")

    painel = cliente.get("/api/painel").json()
    lista = cliente.get("/api/historico").json()

    assert painel["arquivos"] == 2
    assert painel["empresas"] == 30  # o mesmo arquivo duas vezes: cada empresa conta uma vez
    assert len(lista) == 2
    assert lista[0]["leads"] == 30


@pytest.mark.parametrize("id_ruim", ["nao-existe", "..%2F..%2Fapi.py", "20261115-120000-abcdef"])
def test_historico_com_id_invalido_devolve_404(cliente, id_ruim):
    assert cliente.get(f"/api/historico/{id_ruim}").status_code == 404


def test_escolher_porta_pula_porta_ocupada(monkeypatch):
    monkeypatch.setattr(api, "porta_livre", lambda porta: porta == 8001)

    assert api.escolher_porta(8000, tentativas=5) == 8001


def test_escolher_porta_devolve_none_quando_todas_estao_ocupadas(monkeypatch):
    monkeypatch.setattr(api, "porta_livre", lambda porta: False)

    assert api.escolher_porta(8000, tentativas=5) is None
