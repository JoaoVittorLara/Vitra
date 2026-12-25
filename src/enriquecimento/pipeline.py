"""Orquestrador modular da Camada 2 (plugins toggleáveis) e Short-Circuit de Lead Saturado."""

import socket
from pathlib import Path

import httpx
import pandas as pd

from src.enriquecimento.html_leve import enriquecer_site_html
from src.enriquecimento.pagespeed import consultar_pagespeed


def lead_saturado(lead: dict, tecnico: dict | None = None) -> bool:
    """Short-Circuit Nível 2: identifica leads com site já muito maduro (baixa urgência comercial).

    Critério conservador:
    - Nota >= 4,8 e avaliações >= 100
    - Tem site próprio com Raio-X HTML concluído: SSL ativo, pixel/rastreamento ativo e conversão nível 3
    - Se PageSpeed foi medido, desempenho >= 85
    """
    nota_val = lead.get("nota")
    if nota_val is None or pd.isna(nota_val) or float(nota_val) < 4.8:
        return False
    if int(lead.get("avaliacoes") or 0) < 100:
        return False
    if not (bool(lead.get("tem_site")) and not bool(lead.get("site_so_rede_social"))):
        return False
    if not tecnico:
        return False

    html = tecnico.get("html") or {}
    if not html.get("ok"):
        return False
    if not html.get("ssl_ok"):
        return False
    if not (html.get("tem_meta_pixel") or html.get("tem_gtm") or html.get("tem_google_ads")):
        return False
    if int(html.get("nivel_conversao") or 0) < 3:
        return False

    ps = tecnico.get("pagespeed") or {}
    if ps.get("ok") and ps.get("ps_performance") is not None and int(ps["ps_performance"]) < 85:
        return False
    return True


def enriquecer_camada2(
    lead: dict,
    site_url: str | None = None,
    *,
    usar_html: bool = True,
    usar_pagespeed: bool = False,
    dispositivo_pagespeed: str = "mobile",
    categorias_pagespeed: tuple[str, ...] | list[str] = ("performance", "seo"),
    chave_pagespeed: str = "",
    usar_cache: bool = True,
    pasta_cache_tecnico: Path | None = None,
    resolver=socket.getaddrinfo,
    http_client: httpx.Client | None = None,
) -> dict:
    """Executa os plugins habilitados da Camada 2 para um lead com site próprio.

    Devolve resumo técnico sem PII/URLs (pronto para Ficha Compacta e painel de detalhe)
    e separa `screenshot_mobile_b64` para armazenamento estritamente local.
    """
    site_proprio = bool(lead.get("tem_site")) and not bool(lead.get("site_so_rede_social"))
    url_limpa = (site_url or "").strip()
    if not site_proprio or not url_limpa:
        return {"html": None, "pagespeed": None, "resumo_tecnico": None, "fatos": [], "screenshot_mobile_b64": None}

    html_res = None
    ps_res = None
    fatos: list[str] = []

    if usar_html:
        html_res = enriquecer_site_html(
            url_limpa,
            cidade=str(lead.get("cidade") or ""),
            bairro=str(lead.get("bairro") or ""),
            usar_cache=usar_cache,
            pasta_cache=pasta_cache_tecnico,
            resolver=resolver,
            http_client=http_client,
        )
        if html_res.get("ok"):
            fatos.extend(html_res.get("fatos_site") or [])

    if usar_pagespeed:
        ps_res = consultar_pagespeed(
            url_limpa,
            dispositivo=dispositivo_pagespeed,
            categorias=categorias_pagespeed,
            chave_api=chave_pagespeed,
            usar_cache=usar_cache,
            pasta_cache=pasta_cache_tecnico,
            resolver=resolver,
            http_client=http_client,
        )
        if ps_res.get("ok"):
            fatos.extend(ps_res.get("fatos_pagespeed") or [])

    screenshot_b64 = ps_res.get("screenshot_mobile_b64") if ps_res and ps_res.get("ok") else None

    resumo: dict = {}
    if html_res and html_res.get("ok"):
        resumo.update(
            {
                "cms": html_res.get("cms"),
                "ssl_ok": html_res.get("ssl_ok"),
                "tem_meta_pixel": html_res.get("tem_meta_pixel"),
                "tem_gtm": html_res.get("tem_gtm"),
                "tem_google_ads": html_res.get("tem_google_ads"),
                "tem_ga4": html_res.get("tem_ga4"),
                "chatbot": html_res.get("chatbot"),
                "seo_local_ok": html_res.get("seo_local_ok"),
                "ano_copyright": html_res.get("ano_copyright"),
                "site_desatualizado": html_res.get("site_desatualizado"),
                "tem_lgpd": html_res.get("tem_lgpd"),
                "tem_prova_social": html_res.get("tem_prova_social"),
                "nivel_conversao": html_res.get("nivel_conversao"),
            }
        )
    if ps_res and ps_res.get("ok"):
        resumo.update(
            {
                "dispositivo_pagespeed": ps_res.get("dispositivo"),
                "ps_performance": ps_res.get("ps_performance"),
                "ps_seo": ps_res.get("ps_seo"),
                "ps_accessibility": ps_res.get("ps_accessibility"),
                "ps_best_practices": ps_res.get("ps_best_practices"),
                "lcp_s": ps_res.get("lcp_s"),
                "cls": ps_res.get("cls"),
                "viewport_ok": ps_res.get("viewport_ok"),
                "tap_targets_ok": ps_res.get("tap_targets_ok"),
            }
        )

    return {
        "html": html_res,
        "pagespeed": ps_res,
        "resumo_tecnico": resumo or None,
        "fatos": fatos,
        "screenshot_mobile_b64": screenshot_b64,
    }
