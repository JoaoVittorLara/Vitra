"""Os testes não chamam a API real: o cliente é simulado e o cache fica numa pasta temporária."""

from types import SimpleNamespace

import pandas as pd
import pytest
from pydantic import ValidationError

from src import config
from src.llm import classificar, dados_para_llm, limpar_cache_leads, veio_do_cache


class ClienteFalso:
    """Imita o cliente do Groq: devolve sempre o mesmo texto e conta as chamadas."""

    def __init__(self, texto: str):
        self.texto, self.chamadas, self.enviado = texto, 0, None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **pedido):
        self.chamadas += 1
        self.enviado = pedido
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.texto))])


RESPOSTA_VALIDA = (
    '{"bom_lead": true, "prioridade": 1, "tipo_oferta": "site_novo", '
    '"motivo": "Padaria com nota 4,7 e 300 avaliações, sem site próprio. Um site institucional pode captar buscas locais no Google.", '
    '"lacunas": ["Sem site próprio apesar de 300 avaliações", "Sem e-mail comercial visível"], '
    '"gancho_abordagem": "Olá! Vi que a padaria tem ótima avaliação no Google, mas ainda não conta com um site próprio."}'
)


@pytest.fixture
def lead() -> dict:
    return {
        "lead_id": "L0000000001", "empresa": "Empresa Exemplo", "categoria": "Padaria", "bairro": "Centro",
        "cidade": "Cidade Exemplo", "uf": "SP", "nota": 4.7, "avaliacoes": 300, "tipo_telefone": "fixo",
        "tem_site": False, "site_so_rede_social": False, "tem_whatsapp": True, "tem_email": False,
        "tem_instagram": True, "tem_facebook": False, "tem_linkedin": False,
    }  # fmt: skip


def test_classificar_devolve_veredito_validado(lead, tmp_path):
    veredito = classificar(lead, ClienteFalso(RESPOSTA_VALIDA), tmp_path)

    assert veredito.bom_lead is True
    assert veredito.prioridade == 1
    assert veredito.tipo_oferta == "site_novo"
    assert "300 avaliações" in veredito.motivo
    assert len(veredito.lacunas) == 2
    assert veredito.gancho_abordagem.startswith("Olá!")


def test_classificar_na_segunda_vez_le_o_cache_e_nao_chama_a_api(lead, tmp_path):
    """Critério da Fase 4: a segunda execução não chama a API."""
    cliente = ClienteFalso(RESPOSTA_VALIDA)

    primeiro = classificar(lead, cliente, tmp_path)
    segundo = classificar(lead, cliente, tmp_path)

    assert cliente.chamadas == 1
    assert segundo == primeiro


def test_classificar_com_outro_modelo_nao_reaproveita_o_cache(lead, tmp_path, monkeypatch):
    cliente = ClienteFalso(RESPOSTA_VALIDA)
    classificar(lead, cliente, tmp_path)

    monkeypatch.setattr(config, "MODELO", "outro-modelo")
    classificar(lead, cliente, tmp_path)

    assert cliente.chamadas == 2


@pytest.mark.parametrize(
    "resposta",
    [
        '{"bom_lead": true, "prioridade": 5, "tipo_oferta": "site_novo", "motivo": "x", "lacunas": ["a"], "gancho_abordagem": "oi"}',
        '{"bom_lead": true, "prioridade": 1, "tipo_oferta": "site_novo", "lacunas": ["a"], "gancho_abordagem": "oi"}',
        '{"bom_lead": true, "prioridade": 1, "tipo_oferta": "outro", "motivo": "x", "lacunas": ["a"], "gancho_abordagem": "oi"}',
        '{"bom_lead": true, "prioridade": 1, "tipo_oferta": "site_novo", "motivo": "x", "lacunas": [], "gancho_abordagem": "oi"}',
        '{"bom_lead": true, "prioridade": 1, "tipo_oferta": "site_novo", "motivo": "x", "lacunas": ["a"], "gancho_abordagem": "oi", "telefone": "123"}',
        '{"bom_lead": true, "prioridade": 1, "tipo_oferta": "site_novo", "motivo": "   ", "lacunas": ["a"], "gancho_abordagem": "oi"}',
        "isto não é JSON",
    ],
    ids=[
        "prioridade fora de 1 a 3",
        "sem motivo",
        "tipo_oferta desconhecido",
        "lacunas vazia",
        "campo a mais",
        "motivo só com espaços",
        "texto solto",
    ],
)
def test_classificar_com_resposta_fora_do_formato_levanta_erro_e_nao_grava_cache(lead, tmp_path, resposta):
    with pytest.raises(ValidationError):
        classificar(lead, ClienteFalso(resposta), tmp_path)

    assert list(tmp_path.glob("*.json")) == []


def test_classificar_com_cache_corrompido_chama_a_api_de_novo_e_conserta_o_arquivo(lead, tmp_path):
    cliente = ClienteFalso(RESPOSTA_VALIDA)
    classificar(lead, cliente, tmp_path)
    arquivo = next(tmp_path.glob("*.json"))
    arquivo.write_text("arquivo estragado", encoding="utf-8")

    veredito = classificar(lead, cliente, tmp_path)

    assert cliente.chamadas == 2
    assert veredito.prioridade == 1
    assert "bom_lead" in arquivo.read_text(encoding="utf-8")


def test_classificar_nao_envia_empresa_nem_identificador_a_llm(lead, tmp_path):
    cliente = ClienteFalso(RESPOSTA_VALIDA)

    classificar(lead, cliente, tmp_path)

    enviado = " ".join(mensagem["content"] for mensagem in cliente.enviado["messages"])
    assert "Empresa Exemplo" not in enviado
    assert "L0000000001" not in enviado
    assert cliente.enviado["temperature"] == 0


def test_dados_para_llm_troca_nota_vazia_por_nulo(lead):
    dados = dados_para_llm({**lead, "nota": float("nan")})

    assert dados["nota"] is None
    assert dados["qtd_canais"] == 2
    assert dados["faixa_avaliacoes"] == "alta"
    assert dados["perfil_presenca"] == "redes_sem_site"
    assert "empresa" not in dados and "lead_id" not in dados


def test_classificar_com_usar_cache_false_chama_api_de_novo(lead, tmp_path):
    cliente = ClienteFalso(RESPOSTA_VALIDA)
    classificar(lead, cliente, tmp_path)
    classificar(lead, cliente, tmp_path, usar_cache=False)

    assert cliente.chamadas == 2


def test_classificar_com_temperatura_ou_prompt_diferente_usa_chave_propria(lead, tmp_path):
    cliente = ClienteFalso(RESPOSTA_VALIDA)
    classificar(lead, cliente, tmp_path, temperatura=0.0)
    classificar(lead, cliente, tmp_path, temperatura=0.4)
    classificar(lead, cliente, tmp_path, versao_prompt="v3")

    assert cliente.chamadas == 3
    assert cliente.enviado["temperature"] == 0.0
    assert veio_do_cache(lead, tmp_path, temperatura=0.4)
    assert veio_do_cache(lead, tmp_path, versao_prompt="v3")


def test_limpar_cache_leads_apaga_apenas_os_leads_do_lote(lead, tmp_path):
    cliente = ClienteFalso(RESPOSTA_VALIDA)
    outro = {**lead, "lead_id": "L0000000002", "categoria": "Barbearia"}
    classificar(lead, cliente, tmp_path)
    classificar(outro, cliente, tmp_path)

    removidos = limpar_cache_leads(pd.DataFrame([lead]), tmp_path)

    assert removidos == 1
    assert not veio_do_cache(lead, tmp_path)
    assert veio_do_cache(outro, tmp_path)
