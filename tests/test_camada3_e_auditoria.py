"""Testes 100% offline da Camada 3 (DNS MX/NS, links internos, /wp-json), Triagem Top 60 e Mini-Auditoria HTML."""

from types import SimpleNamespace

import httpx
import pandas as pd

from src.auditoria import gerar_html_auditoria
from src.enriquecimento.camada1_csv import selecionar_top_triagem
from src.enriquecimento.camada3_profundo import (
    enriquecer_camada3,
    inspecionar_dns,
    verificar_saude_links,
    verificar_wordpress_posts,
)


def _dns_publico(host, port, type=0):
    return [(2, 1, 6, "", ("93.184.216.34", port))]


class _ResolverDnsFalso:
    def __init__(self, ns=None, mx=None):
        self.ns = ns or []
        self.mx = mx or []
        self.chamadas = 0

    def resolve(self, dominio, tipo):
        self.chamadas += 1
        if tipo == "NS":
            if not self.ns:
                raise RuntimeError("NXDOMAIN")
            return self.ns
        if tipo == "MX":
            if not self.mx:
                raise RuntimeError("NoAnswer")
            return [SimpleNamespace(exchange=x) for x in self.mx]
        raise RuntimeError("unsupported")


def test_inspecionar_dns_identifica_cloudflare_google_workspace_e_usa_cache(tmp_path):
    res_falso = _ResolverDnsFalso(
        ns=["ns1.cloudflare.com.", "ns2.cloudflare.com."],
        mx=["aspmx.l.google.com."],
    )

    r1 = inspecionar_dns("https://empresa-real.com.br", pasta_cache=tmp_path, resolver=_dns_publico, dns_resolver=res_falso)
    r2 = inspecionar_dns("https://empresa-real.com.br", pasta_cache=tmp_path, resolver=_dns_publico, dns_resolver=res_falso)

    assert r1["ok"] is True
    assert r1["dns_provedor_ns"] == "Cloudflare"
    assert r1["dns_provedor_mx"] == "Google Workspace"
    assert r1["tem_email_corporativo_mx"] is True
    assert r2["do_cache_tecnico"] is True
    assert res_falso.chamadas == 2  # apenas 1 consulta NS + 1 MX na primeira chamada


def test_inspecionar_dns_recusa_alvo_interno_ou_example(tmp_path):
    res_falso = _ResolverDnsFalso(ns=["ns1.cloudflare.com."])
    assert inspecionar_dns("http://127.0.0.1", pasta_cache=tmp_path, resolver=_dns_publico, dns_resolver=res_falso)["ok"] is False
    assert inspecionar_dns("https://padaria.example", pasta_cache=tmp_path, resolver=_dns_publico, dns_resolver=res_falso)["ok"] is False
    assert res_falso.chamadas == 0


def test_verificar_saude_links_detecta_404_interno_e_cacheia(tmp_path):
    chamadas = []

    def handler(request: httpx.Request) -> httpx.Response:
        chamadas.append(request.url.path)
        if request.url.path == "/agendar":
            return httpx.Response(404)
        return httpx.Response(200)

    with httpx.Client(transport=httpx.MockTransport(handler)) as cliente_http:
        r1 = verificar_saude_links(
            "https://clinica-real.com.br",
            ["/agendar", "/contato", "/sobre"],
            pasta_cache=tmp_path,
            resolver=_dns_publico,
            http_client=cliente_http,
        )
        r2 = verificar_saude_links(
            "https://clinica-real.com.br",
            ["/agendar", "/contato", "/sobre"],
            pasta_cache=tmp_path,
            resolver=_dns_publico,
            http_client=cliente_http,
        )

    assert r1["ok"] is True
    assert r1["links_testados"] == 3
    assert r1["links_quebrados"] == 1
    assert "1 link interno quebrado" in r1["fatos_links"]
    assert r2["do_cache_tecnico"] is True
    assert len(chamadas) == 3


def test_verificar_wordpress_posts_detecta_blog_abandonado_e_ignora_outros_cms(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"date": "2021-06-15T10:00:00"}])

    with httpx.Client(transport=httpx.MockTransport(handler)) as cliente_http:
        r_wix = verificar_wordpress_posts("https://site-real.com.br", "Wix", pasta_cache=tmp_path, resolver=_dns_publico, http_client=cliente_http)
        r_wp = verificar_wordpress_posts(
            "https://site-real.com.br", "WordPress", pasta_cache=tmp_path, resolver=_dns_publico, http_client=cliente_http, ano_atual=2026
        )

    assert r_wix["ok"] is False
    assert r_wp["ok"] is True
    assert r_wp["wp_ultimo_post_ano"] == 2021
    assert r_wp["wp_blog_abandonado"] is True


def test_enriquecer_camada3_herda_camada2_e_soma_dns_links_wp_sem_http(tmp_path):
    html_wp = (
        '<html><head><title>Clínica Curitiba</title><meta name="generator" content="WordPress"></head>'
        '<body><a href="/agendar">Agendar</a><a href="/contato">Contato</a></body></html>'
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if "/wp-json/" in request.url.path:
            return httpx.Response(200, json=[{"date": "2020-02-01T00:00:00"}])
        if request.url.path == "/agendar":
            return httpx.Response(404)
        return httpx.Response(200, text=html_wp, headers={"content-type": "text/html"})

    lead = {"cidade": "Curitiba", "bairro": "Centro", "tem_site": True, "site_so_rede_social": False}
    dns_falso = _ResolverDnsFalso(ns=["ns1.registro.br."], mx=[])

    with httpx.Client(transport=httpx.MockTransport(handler)) as cliente_http:
        res = enriquecer_camada3(
            lead,
            "https://clinica-real.com.br",
            usar_html=True,
            usar_pagespeed=False,
            usar_dns=True,
            usar_saude_links=True,
            pasta_cache_tecnico=tmp_path,
            resolver=_dns_publico,
            dns_resolver=dns_falso,
            http_client=cliente_http,
        )

    tec = res["resumo_tecnico"]
    assert tec["cms"] == "WordPress"
    assert tec["dns_provedor_ns"] == "Registro.br"
    assert tec["tem_email_corporativo_mx"] is False
    assert tec["links_quebrados"] == 1
    assert tec["wp_ultimo_post_ano"] == 2020
    assert tec["site_desatualizado"] is True
    assert "http" not in str(tec).lower()


def test_selecionar_top_triagem_seleciona_os_60_maiores_scores():
    df = pd.DataFrame(
        [{"lead_id": f"L{i:03d}", "score_rapido": i % 100, "avaliacoes": i * 2} for i in range(1, 81)]
    )
    top = selecionar_top_triagem(df, limite=60)

    assert len(top) == 60
    assert "L080" in top
    assert "L001" not in top


def test_gerar_html_auditoria_escapa_xss_e_embute_pagespeed_screenshot_e_top3():
    lead = {
        "empresa": '<script>alert("xss")</script> Padaria Aurora',
        "categoria": "Padaria",
        "bairro": "Centro",
        "cidade": "Curitiba",
        "uf": "PR",
        "nota": 4.8,
        "avaliacoes": 320,
        "tem_site": True,
        "site_so_rede_social": False,
        "benchmark_fato": "nota 4,8 acima da média do bairro (4,3)",
        "tese_venda": "Site atual lento perde buscas locais.",
        "melhorias_top3": ["Melhorar LCP mobile", "Instalar Meta Pixel", "Ativar agendamento online"],
        "tecnico": {
            "cms": "WordPress",
            "ssl_ok": True,
            "ps_performance": 41,
            "ps_seo": 89,
            "dns_provedor_ns": "Cloudflare",
            "tem_email_corporativo_mx": True,
            "dns_provedor_mx": "Google Workspace",
        },
    }
    html_out = gerar_html_auditoria(
        lead,
        {"data": "2026-12-25T18:00:00"},
        screenshot_b64="data:image/jpeg;base64,/9j/4AAQSkZJRg==",
    )

    assert "<script>alert" not in html_out
    assert "&lt;script&gt;alert" in html_out
    assert "41/100" in html_out
    assert "Cloudflare" in html_out
    assert "Google Workspace" in html_out
    assert "data:image/jpeg;base64,/9j/4AAQSkZJRg==" in html_out
    assert "Melhorar LCP mobile" in html_out
    assert "window.print()" in html_out
