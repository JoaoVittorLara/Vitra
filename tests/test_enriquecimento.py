"""Testes 100% offline do pacote src/enriquecimento/ (Camada 1, anti-SSRF, HTML leve, PageSpeed e cache)."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pandas as pd
import pytest

from src.enriquecimento.cache_tecnico import gravar_cache, ler_cache, limpar_cache_tecnico
from src.enriquecimento.camada1_csv import (
    email_eh_gratuito,
    enriquecer_camada1,
    score_triagem_rapida,
    validar_whatsapp_br,
)
from src.enriquecimento.html_leve import analisar_html, enriquecer_site_html, url_publica_segura
from src.enriquecimento.pagespeed import consultar_pagespeed, extrair_metricas_pagespeed
from src.enriquecimento.pipeline import enriquecer_camada2, lead_saturado


def _dns_publico(host, port, type=0):
    return [(2, 1, 6, "", ("93.184.216.34", port))]


def _dns_privado(host, port, type=0):
    return [(2, 1, 6, "", ("192.168.0.10", port))]


# ---------- Camada 1 (Offline CSV) ----------


def test_camada1_benchmarking_por_bairro_e_fallback_cidade():
    leads = pd.DataFrame(
        [
            {
                "lead_id": "L1", "empresa": "Padaria Sol", "categoria": "Padaria", "bairro": "Centro",
                "cidade": "Curitiba", "uf": "PR", "nota": 4.9, "avaliacoes": 300, "tipo_telefone": "fixo",
                "tem_site": False, "site_so_rede_social": False, "tem_whatsapp": True, "tem_email": False,
                "tem_instagram": True, "tem_facebook": False, "tem_linkedin": False, "qtd_canais": 2,
                "faixa_avaliacoes": "alta", "perfil_presenca": "redes_sem_site",
            },
            {
                "lead_id": "L2", "empresa": "Padaria Lua", "categoria": "Padaria", "bairro": "Centro",
                "cidade": "Curitiba", "uf": "PR", "nota": 4.1, "avaliacoes": 100, "tipo_telefone": "fixo",
                "tem_site": False, "site_so_rede_social": False, "tem_whatsapp": True, "tem_email": False,
                "tem_instagram": True, "tem_facebook": False, "tem_linkedin": False, "qtd_canais": 2,
                "faixa_avaliacoes": "alta", "perfil_presenca": "redes_sem_site",
            },
            {
                "lead_id": "L3", "empresa": "Padaria Estrela", "categoria": "Padaria", "bairro": "Batel",
                "cidade": "Curitiba", "uf": "PR", "nota": 4.5, "avaliacoes": 200, "tipo_telefone": "fixo",
                "tem_site": True, "site_so_rede_social": False, "tem_whatsapp": True, "tem_email": True,
                "tem_instagram": True, "tem_facebook": False, "tem_linkedin": False, "qtd_canais": 4,
                "faixa_avaliacoes": "alta", "perfil_presenca": "site_proprio",
            },
        ]
    )

    out = enriquecer_camada1(leads)

    assert out.loc[0, "benchmark_escopo"] == "bairro"
    assert out.loc[0, "nota_media_local"] == 4.5
    assert out.loc[0, "delta_nota_local"] == 0.4
    assert "acima da média" in out.loc[0, "benchmark_fato"]
    # L3 está sozinha no Batel -> cai para média da cidade (4.9 + 4.1 + 4.5) / 3 = 4.5
    assert out.loc[2, "benchmark_escopo"] == "cidade"
    assert out.loc[2, "nota_media_local"] == 4.5


def test_camada1_detector_de_redes_e_validador_contato_sem_pii():
    leads = pd.DataFrame(
        [
            {
                "lead_id": "L1", "empresa": "Odonto VitaPrime Centro", "categoria": "Clínica odontológica",
                "bairro": "Centro", "cidade": "Curitiba", "uf": "PR", "nota": 4.8, "avaliacoes": 200,
                "tipo_telefone": "celular", "tem_site": True, "site_so_rede_social": False,
                "tem_whatsapp": True, "tem_email": True, "tem_instagram": True, "tem_facebook": False,
                "tem_linkedin": False, "qtd_canais": 4, "faixa_avaliacoes": "alta", "perfil_presenca": "site_proprio",
            },
            {
                "lead_id": "L2", "empresa": "Odonto VitaPrime Batel", "categoria": "Clínica odontológica",
                "bairro": "Batel", "cidade": "Curitiba", "uf": "PR", "nota": 4.7, "avaliacoes": 150,
                "tipo_telefone": "celular", "tem_site": True, "site_so_rede_social": False,
                "tem_whatsapp": True, "tem_email": True, "tem_instagram": True, "tem_facebook": False,
                "tem_linkedin": False, "qtd_canais": 4, "faixa_avaliacoes": "alta", "perfil_presenca": "site_proprio",
            },
            {
                "lead_id": "L3", "empresa": "Sorriso Livre", "categoria": "Clínica odontológica",
                "bairro": "Água Verde", "cidade": "Curitiba", "uf": "PR", "nota": 3.5, "avaliacoes": 10,
                "tipo_telefone": "fixo", "tem_site": False, "site_so_rede_social": False,
                "tem_whatsapp": False, "tem_email": False, "tem_instagram": False, "tem_facebook": False,
                "tem_linkedin": False, "qtd_canais": 0, "faixa_avaliacoes": "poucas", "perfil_presenca": "sem_presenca",
            },
        ]
    )
    contatos = {
        "L1": {"whatsapp": "(12) 90000-0101", "site_url": "https://vitaprime.example"},
        "L2": {"whatsapp": "(12) 90000-0102", "site_url": "https://vitaprime.example"},
    }
    emails = {"L1": "contato@gmail.com", "L2": "contato@vitaprime.example"}

    out = enriquecer_camada1(leads, contatos_locais=contatos, emails_brutos=emails)

    assert bool(out.loc[0, "is_rede"]) is True
    assert int(out.loc[0, "unidades_no_csv"]) == 2
    assert bool(out.loc[2, "is_rede"]) is False
    assert bool(out.loc[0, "whatsapp_valido"]) is True
    assert bool(out.loc[0, "email_gratuito_com_site"]) is True
    assert bool(out.loc[1, "email_gratuito_com_site"]) is False
    # Link wa.me gerado apenas no dicionário local de contatos, nunca no DataFrame
    assert contatos["L1"]["link_whatsapp"] == "https://wa.me/5512900000101"
    texto_df = out.to_json(orient="records")
    for proibido in ("@gmail", "wa.me", "http", "90000-0101"):
        assert proibido not in texto_df
    # Score determinístico: bom lead pontua muito acima de lead reprovado pelas 5 regras
    assert out.loc[0, "score_rapido"] > out.loc[2, "score_rapido"]
    assert out.loc[2, "score_rapido"] <= 25


def test_validadores_regex_whatsapp_e_email():
    assert validar_whatsapp_br("(12) 90000-0101") == (True, "https://wa.me/5512900000101")
    assert validar_whatsapp_br("(12) 3000-0101") == (False, None)
    assert email_eh_gratuito("dono@gmail.com") is True
    assert email_eh_gratuito("contato@empresa.example") is False


# ---------- Anti-SSRF ----------


@pytest.mark.parametrize(
    "url_perigosa",
    [
        "http://localhost/admin",
        "http://127.0.0.1:8000/",
        "http://192.168.1.1/",
        "http://10.0.0.5/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "https://padaria.example",
        "https://user:pass@sitepublico.org",
    ],
)
def test_url_publica_segura_recusa_alvos_internos_e_reservados(url_perigosa):
    assert url_publica_segura(url_perigosa, resolver=_dns_publico) is None


def test_url_publica_segura_recusa_dominio_que_resolve_para_ip_privado():
    assert url_publica_segura("https://site-interno.com.br", resolver=_dns_privado) is None
    assert url_publica_segura("https://site-real.com.br", resolver=_dns_publico) == "https://site-real.com.br"


# ---------- Raio-X HTML Leve ----------


HTML_FIXTURE = """<!doctype html>
<html>
<head>
  <title>Clínica Sorriso | Dentista em Curitiba</title>
  <meta name="description" content="Atendimento odontológico no Centro de Curitiba.">
  <meta name="generator" content="WordPress 6.4">
  <script src="https://connect.facebook.net/en_US/fbevents.js"></script>
  <script>fbq('init', '123456');</script>
  <script src="https://www.googletagmanager.com/gtm.js?id=GTM-ABC123"></script>
  <script src="https://code.jivosite.com/widget/xyz"></script>
</head>
<body>
  <h1>Odontologia Moderna no Centro</h1>
  <section><h2>Depoimentos de clientes</h2></section>
  <a href="https://wa.me/5512900000199">Chamar no WhatsApp</a>
  <a href="/politica-de-privacidade">Política de Privacidade</a>
  <footer>© 2020 Clínica Sorriso. Todos os direitos reservados.</footer>
</body>
</html>
"""


def test_analisar_html_extrai_todos_os_sinais_sem_vazar_url():
    res = analisar_html(HTML_FIXTURE, url_final="https://clinica-real.com.br", cidade="Curitiba", bairro="Centro", ano_atual=2026)

    assert res["ok"] is True
    assert res["cms"] == "WordPress"
    assert res["tem_meta_pixel"] is True
    assert res["tem_gtm"] is True
    assert res["chatbot"] == "JivoChat"
    assert res["seo_local_ok"] is True
    assert res["tem_meta_description"] is True
    assert res["ano_copyright"] == 2020
    assert res["site_desatualizado"] is True
    assert res["ssl_ok"] is True
    assert res["tem_lgpd"] is True
    assert res["tem_prova_social"] is True
    assert res["nivel_conversao"] == 2
    assert "http" not in " ".join(res["fatos_site"]).lower()


def test_enriquecer_site_html_usa_cache_local_e_faz_apenas_1_get(tmp_path):
    chamadas = []

    def handler(request: httpx.Request) -> httpx.Response:
        chamadas.append(str(request.url))
        return httpx.Response(200, text=HTML_FIXTURE, headers={"content-type": "text/html; charset=utf-8"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as cliente_http:
        r1 = enriquecer_site_html(
            "https://clinica-real.com.br",
            cidade="Curitiba",
            bairro="Centro",
            pasta_cache=tmp_path,
            resolver=_dns_publico,
            http_client=cliente_http,
        )
        r2 = enriquecer_site_html(
            "https://clinica-real.com.br",
            cidade="Curitiba",
            bairro="Centro",
            pasta_cache=tmp_path,
            resolver=_dns_publico,
            http_client=cliente_http,
        )

    assert len(chamadas) == 1
    assert r1["do_cache_tecnico"] is False
    assert r2["do_cache_tecnico"] is True
    assert r2["cms"] == "WordPress"


# ---------- Cache Técnico com TTL ----------


def test_cache_tecnico_respeita_ttl_e_limpeza(tmp_path):
    agora = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    gravar_cache("html_leve", "https://site-real.com.br", {"cms": "Wix"}, ttl_dias=10, pasta=tmp_path, agora=agora)

    assert ler_cache("html_leve", "https://site-real.com.br/", pasta=tmp_path, agora=agora + timedelta(days=9)) == {"cms": "Wix"}
    assert ler_cache("html_leve", "https://site-real.com.br", pasta=tmp_path, agora=agora + timedelta(days=11)) is None
    assert limpar_cache_tecnico(tmp_path) == 1


# ---------- PageSpeed Insights Mockado ----------


PAYLOAD_PS_MOCK = {
    "lighthouseResult": {
        "categories": {
            "performance": {"score": 0.42},
            "seo": {"score": 0.88},
            "accessibility": {"score": 0.91},
            "best-practices": {"score": 0.95},
        },
        "audits": {
            "largest-contentful-paint": {"numericValue": 4820.0},
            "cumulative-layout-shift": {"numericValue": 0.14},
            "viewport": {"score": 1},
            "tap-targets": {"score": 0},
            "final-screenshot": {"details": {"data": "data:image/jpeg;base64,/9j/4AAQSkZJRg=="}},
        },
    }
}


def test_pagespeed_extrai_notas_screenshot_e_usa_cache(tmp_path):
    chamadas = []

    def handler(request: httpx.Request) -> httpx.Response:
        chamadas.append(str(request.url))
        return httpx.Response(200, json=PAYLOAD_PS_MOCK)

    with httpx.Client(transport=httpx.MockTransport(handler)) as cliente_http:
        r1 = consultar_pagespeed(
            "https://site-real.com.br",
            dispositivo="mobile",
            categorias=("performance", "seo"),
            pasta_cache=tmp_path,
            resolver=_dns_publico,
            http_client=cliente_http,
        )
        r2 = consultar_pagespeed(
            "https://site-real.com.br",
            dispositivo="mobile",
            categorias=("performance", "seo"),
            pasta_cache=tmp_path,
            resolver=_dns_publico,
            http_client=cliente_http,
        )

    assert len(chamadas) == 1
    assert r1["ok"] is True
    assert r1["ps_performance"] == 42
    assert r1["ps_seo"] == 88
    assert r1["lcp_s"] == 4.8
    assert r1["screenshot_mobile_b64"].startswith("data:image/jpeg;base64,")
    assert r2["do_cache_tecnico"] is True


def test_pagespeed_faz_fallback_silencioso_em_erro_de_rede(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="erro interno")

    with httpx.Client(transport=httpx.MockTransport(handler)) as cliente_http:
        res = consultar_pagespeed(
            "https://site-real.com.br",
            pasta_cache=tmp_path,
            resolver=_dns_publico,
            http_client=cliente_http,
        )

    assert res["ok"] is False
    assert res["pagespeed_erro"] == "status_500"
    assert res["fatos_pagespeed"] == []


# ---------- Pipeline Camada 2 & Short-Circuit Lead Saturado ----------


def test_lead_saturado_detecta_apenas_site_muito_maduro():
    lead_maduro = {
        "nota": 4.9,
        "avaliacoes": 350,
        "tem_site": True,
        "site_so_rede_social": False,
    }
    tec_maduro = {
        "html": {"ok": True, "ssl_ok": True, "tem_meta_pixel": True, "nivel_conversao": 3},
        "pagespeed": {"ok": True, "ps_performance": 92},
    }
    tec_lento = {
        "html": {"ok": True, "ssl_ok": True, "tem_meta_pixel": True, "nivel_conversao": 3},
        "pagespeed": {"ok": True, "ps_performance": 48},
    }
    tec_sem_agendamento = {
        "html": {"ok": True, "ssl_ok": True, "tem_meta_pixel": True, "nivel_conversao": 2},
    }

    assert lead_saturado(lead_maduro, tec_maduro) is True
    assert lead_saturado(lead_maduro, tec_lento) is False
    assert lead_saturado(lead_maduro, tec_sem_agendamento) is False


def test_enriquecer_camada2_separa_screenshot_e_mantem_resumo_sem_pii(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        if "googleapis.com" in str(request.url):
            return httpx.Response(200, json=PAYLOAD_PS_MOCK)
        return httpx.Response(200, text=HTML_FIXTURE, headers={"content-type": "text/html"})

    lead = {
        "cidade": "Curitiba",
        "bairro": "Centro",
        "tem_site": True,
        "site_so_rede_social": False,
    }
    with httpx.Client(transport=httpx.MockTransport(handler)) as cliente_http:
        res = enriquecer_camada2(
            lead,
            "https://clinica-real.com.br",
            usar_html=True,
            usar_pagespeed=True,
            pasta_cache_tecnico=tmp_path,
            resolver=_dns_publico,
            http_client=cliente_http,
        )

    assert res["screenshot_mobile_b64"].startswith("data:image/jpeg;base64,")
    assert res["resumo_tecnico"]["cms"] == "WordPress"
    assert res["resumo_tecnico"]["ps_performance"] == 42
    assert "screenshot_mobile_b64" not in res["resumo_tecnico"]
    assert "http" not in str(res["resumo_tecnico"]).lower()
