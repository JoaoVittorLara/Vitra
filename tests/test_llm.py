"""Os testes não chamam a API real: o cliente é simulado e o cache fica numa pasta temporária."""

from types import SimpleNamespace

import pandas as pd
import pytest
from pydantic import ValidationError

from src import config
from src.llm import (
    classificar,
    classificar_lote,
    dados_para_llm,
    limpar_cache_leads,
    montar_ficha_compacta,
    veio_do_cache,
)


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


def test_ficha_compacta_nunca_inclui_pii_nem_empresa(lead):
    lead_completo = {
        **lead,
        "telefone": "(12) 3000-0101",
        "whatsapp": "(12) 90000-0101",
        "email": "dono@padaria.example",
        "site_url": "https://padaria.example",
        "benchmark_fato": "nota 4,7 acima da média do bairro (4,3)",
        "is_rede": True,
        "unidades_no_csv": 3,
        "email_gratuito_com_site": True,
    }
    ficha = montar_ficha_compacta(lead_completo, idx_lote=1, tecnico={"fatos": ["CMS: WordPress", "PageSpeed mobile: 38/100"]})

    assert ficha.startswith("#1 | Padaria")
    assert "WordPress" in ficha
    assert "38/100" in ficha
    for proibido in ("Empresa Exemplo", "L0000000001", "3000-0101", "90000-0101", "@padaria", "http", "wa.me"):
        assert proibido not in ficha


def test_classificar_lote_envia_5_leads_em_1_chamada_e_reaproveita_cache_por_lead(lead, tmp_path):
    lote_leads = [{**lead, "lead_id": f"L00{i}", "avaliacoes": 100 + i * 10} for i in range(1, 6)]
    resposta_lote = (
        '{"resultados": ['
        + ",".join(
            f'{{"id": {i}, "bom": true, "prio": 1, "oferta": "site_novo", '
            f'"motivo": "Lead {i} com boa avaliação.", "lacunas": ["Sem site próprio"], "msg": "Olá!"}}'
            for i in range(1, 6)
        )
        + "]}"
    )
    cliente = ClienteFalso(resposta_lote)

    res1 = classificar_lote(lote_leads, cliente=cliente, pasta_cache=tmp_path, tamanho_lote=5, pausa_entre_lotes=0.0)
    assert cliente.chamadas == 1
    assert len(res1) == 5
    assert all(ver.bom_lead and not do_cache for ver, do_cache in res1)

    # Segunda chamada com mesma persona lê 100% do cache (0 chamadas à API)
    res2 = classificar_lote(lote_leads, cliente=cliente, pasta_cache=tmp_path, tamanho_lote=5, pausa_entre_lotes=0.0)
    assert cliente.chamadas == 1
    assert all(do_cache for _, do_cache in res2)

    # Persona diferente invalida a chave do cache e chama novamente
    res3 = classificar_lote(
        lote_leads, cliente=cliente, pasta_cache=tmp_path, persona="trafego_seo", tamanho_lote=5, pausa_entre_lotes=0.0
    )
    assert cliente.chamadas == 2
    assert all(not do_cache for _, do_cache in res3)


def test_classificar_lote_faz_fallback_unitario_quando_item_falta(lead, tmp_path):
    lote_leads = [lead, {**lead, "lead_id": "L002", "categoria": "Barbearia"}]
    respostas = iter(
        [
            '{"resultados": [{"id": 1, "bom": true, "prio": 1, "oferta": "site_novo", "motivo": "Ok 1.", "lacunas": ["Sem site"], "msg": "Oi"}]}',
            '{"resultados": [{"id": 1, "bom": true, "prio": 2, "oferta": "site_novo", "motivo": "Ok 2 fallback.", "lacunas": ["Sem site"], "msg": "Oi 2"}]}',
        ]
    )

    class ClienteSequencia:
        def __init__(self):
            self.chamadas = 0
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

        def _create(self, **pedido):
            self.chamadas += 1
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=next(respostas)))])

    cliente = ClienteSequencia()
    res = classificar_lote(lote_leads, cliente=cliente, pasta_cache=tmp_path, tamanho_lote=5, pausa_entre_lotes=0.0)

    assert cliente.chamadas == 2
    assert res[0][0].motivo == "Ok 1."
    assert res[1][0].motivo == "Ok 2 fallback."


def test_lote_envia_max_completion_tokens_e_reasoning_effort_low_para_gpt_oss(lead, tmp_path):
    resposta = '{"resultados": [{"id": 1, "bom": true, "prio": 1, "oferta": "site_novo", "motivo": "Ok.", "lacunas": ["Sem site"], "msg": "Oi"}]}'
    cliente = ClienteFalso(resposta)

    classificar_lote([lead], cliente=cliente, pasta_cache=tmp_path, tamanho_lote=5, pausa_entre_lotes=0.0)

    assert "max_tokens" not in cliente.enviado
    assert cliente.enviado["max_completion_tokens"] >= 2048
    if "gpt-oss" in config.MODELO.lower():
        assert cliente.enviado["reasoning_effort"] == "low"


def test_lote_faz_fallback_strict_false_e_unitario_em_http_400(lead, tmp_path):
    class Erro400(Exception):
        status_code = 400

    lote_leads = [lead, {**lead, "lead_id": "L002", "categoria": "Barbearia"}]
    pedidos = []

    class Cliente400EmLote:
        def __init__(self):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

        def _create(self, **pedido):
            pedidos.append(pedido)
            # Recusa lote com mais de 1 ficha (#2 presente), mas aceita ficha unitária com strict=False
            conteudo = pedido["messages"][1]["content"]
            if "#2 |" in conteudo:
                raise Erro400("json_validate_failed")
            if pedido["response_format"]["json_schema"]["strict"]:
                raise Erro400("strict unsupported")
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content='{"resultados": [{"id": 1, "bom": true, "prio": 2, "oferta": "site_novo", "motivo": "Recuperado.", "lacunas": ["Sem site"], "msg": "Olá!"}]}'
                        )
                    )
                ]
            )

    res = classificar_lote(lote_leads, cliente=Cliente400EmLote(), pasta_cache=tmp_path, tamanho_lote=5, pausa_entre_lotes=0.0)

    assert len(res) == 2
    assert all(ver.motivo == "Recuperado." for ver, _ in res)
    assert any(p["response_format"]["json_schema"]["strict"] is False for p in pedidos)


def test_classificar_lote_profundo_v6_retorna_tese_top3_e_3_abordagens(lead, tmp_path):
    lote_leads = [lead, {**lead, "lead_id": "L002", "categoria": "Barbearia"}]
    resposta_v6 = (
        '{"resultados": ['
        '{"id": 1, "bom": true, "prio": 1, "oferta": "site_novo", "motivo": "Boa nota 4,7.", '
        '"lacunas": ["Sem site próprio"], "tese": "Perde buscas no Google local.", '
        '"top3": ["Criar site rápido", "Instalar Pixel", "Botão WhatsApp"], '
        '"ab_curta": "Oi! Vi sua padaria bem avaliada.", '
        '"ab_consultiva": "Parabéns pela nota 4,7! Notei que ainda não tem site.", '
        '"ab_audio": "Oi pessoal, tudo bem? Passei aqui porque vi a avaliação excelente de vocês no Google."},'
        '{"id": 2, "bom": true, "prio": 1, "oferta": "site_novo", "motivo": "Barbearia forte.", '
        '"lacunas": ["Sem site"], "tese": "Pode captar agendamentos.", '
        '"top3": ["Landing page", "SEO local", "Agendamento online"], '
        '"ab_curta": "Olá! Vi a barbearia no Google.", '
        '"ab_consultiva": "Ótima reputação local, um site traria mais clientes.", '
        '"ab_audio": "Fala pessoal, vi a barbearia de vocês super bem avaliada no Google."}'
        "]}"
    )
    cliente = ClienteFalso(resposta_v6)

    res = classificar_lote(
        lote_leads,
        cliente=cliente,
        pasta_cache=tmp_path,
        versao_prompt="v6",
        tamanho_lote=3,
        pausa_entre_lotes=0.0,
    )

    assert cliente.chamadas == 1
    assert cliente.enviado["max_completion_tokens"] >= 3072
    ver1, do_cache1 = res[0]
    assert not do_cache1
    assert ver1.tese_venda == "Perde buscas no Google local."
    assert len(ver1.melhorias_top3) == 3
    assert set(ver1.abordagens) == {"curta", "consultiva", "audio_30s"}
    assert ver1.gancho_abordagem == ver1.abordagens["curta"]
