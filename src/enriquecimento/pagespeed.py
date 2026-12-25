"""Camada 2 (PageSpeed Insights API v5): métricas reais + print mobile nativo, sem Playwright."""

import logging
import socket
from pathlib import Path

import httpx

from src import config
from src.enriquecimento.cache_tecnico import gravar_cache, ler_cache
from src.enriquecimento.html_leve import url_publica_segura

log = logging.getLogger(__name__)

ENDPOINT_PAGESPEED = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
DISPOSITIVOS_VALIDOS = ("mobile", "desktop")
CATEGORIAS_VALIDAS = ("performance", "seo", "accessibility", "best-practices")
TIMEOUT_PAGESPEED = 25.0


def _nota_categoria(categorias_json: dict, nome: str) -> int | None:
    bloco = categorias_json.get(nome)
    if not isinstance(bloco, dict) or bloco.get("score") is None:
        return None
    return int(round(float(bloco["score"]) * 100))


def extrair_metricas_pagespeed(payload: dict, dispositivo: str = "mobile") -> dict:
    """Extrai notas (0..100), Core Web Vitals, auditorias mobile e screenshot final do JSON da API."""
    lh = payload.get("lighthouseResult") or {}
    cats = lh.get("categories") or {}
    audits = lh.get("audits") or {}

    ps_perf = _nota_categoria(cats, "performance")
    ps_seo = _nota_categoria(cats, "seo")
    ps_acess = _nota_categoria(cats, "accessibility")
    ps_boas = _nota_categoria(cats, "best-practices")

    lcp_ms = (audits.get("largest-contentful-paint") or {}).get("numericValue")
    lcp_s = round(float(lcp_ms) / 1000.0, 1) if lcp_ms is not None else None

    cls_raw = (audits.get("cumulative-layout-shift") or {}).get("numericValue")
    cls_val = round(float(cls_raw), 2) if cls_raw is not None else None

    vp_score = (audits.get("viewport") or {}).get("score")
    viewport_ok = bool(vp_score == 1) if vp_score is not None else None

    tap_score = (audits.get("tap-targets") or {}).get("score")
    tap_targets_ok = bool(tap_score == 1) if tap_score is not None else None

    screenshot_b64 = ((audits.get("final-screenshot") or {}).get("details") or {}).get("data")
    if not isinstance(screenshot_b64, str) or not screenshot_b64.startswith("data:image/"):
        screenshot_b64 = None

    fatos: list[str] = []
    rotulo_disp = "mobile" if dispositivo == "mobile" else "desktop"
    if ps_perf is not None:
        fatos.append(f"PageSpeed {rotulo_disp}: {ps_perf}/100")
    if ps_seo is not None:
        fatos.append(f"SEO técnico: {ps_seo}/100")
    if ps_acess is not None:
        fatos.append(f"Acessibilidade: {ps_acess}/100")
    if ps_boas is not None:
        fatos.append(f"Boas práticas: {ps_boas}/100")
    if lcp_s is not None and lcp_s >= 3.0:
        fatos.append(f"LCP lento ({str(lcp_s).replace('.', ',')}s)")
    if viewport_ok is False:
        fatos.append("Viewport mobile ausente")

    return {
        "ok": True,
        "dispositivo": dispositivo,
        "ps_performance": ps_perf,
        "ps_seo": ps_seo,
        "ps_accessibility": ps_acess,
        "ps_best_practices": ps_boas,
        "lcp_s": lcp_s,
        "cls": cls_val,
        "viewport_ok": viewport_ok,
        "tap_targets_ok": tap_targets_ok,
        "screenshot_mobile_b64": screenshot_b64,
        "fatos_pagespeed": fatos,
    }


def consultar_pagespeed(
    url: str,
    dispositivo: str = "mobile",
    categorias: tuple[str, ...] | list[str] = ("performance", "seo"),
    chave_api: str = "",
    usar_cache: bool = True,
    pasta_cache: Path | None = None,
    resolver=socket.getaddrinfo,
    http_client: httpx.Client | None = None,
) -> dict:
    """Consulta a API Google PageSpeed Insights v5 com cache de 10 dias e fallback silencioso em erro.

    A chave nunca é gravada em disco nem registrada em log.
    """
    if dispositivo not in DISPOSITIVOS_VALIDOS:
        dispositivo = "mobile"
    cats_limpas = tuple(sorted({c for c in categorias if c in CATEGORIAS_VALIDAS}) or ["performance"])

    url_validada = url_publica_segura(url, resolver=resolver)
    if not url_validada:
        return {"ok": False, "pagespeed_erro": "url_recusada", "fatos_pagespeed": []}

    opcoes_cache = {"strategy": dispositivo, "categories": list(cats_limpas)}
    if usar_cache:
        em_cache = ler_cache("pagespeed", url_validada, opcoes=opcoes_cache, pasta=pasta_cache)
        if em_cache is not None:
            return {**em_cache, "do_cache_tecnico": True}

    chave = (chave_api or "").strip() or config.chave_pagespeed()
    params: list[tuple[str, str]] = [("url", url_validada), ("strategy", dispositivo)]
    for cat in cats_limpas:
        params.append(("category", cat))
    if chave:
        params.append(("key", chave))

    proprio = http_client is None
    cliente = http_client or httpx.Client(timeout=TIMEOUT_PAGESPEED)
    try:
        resp = cliente.get(ENDPOINT_PAGESPEED, params=params)
        if resp.status_code >= 400:
            return {"ok": False, "pagespeed_erro": f"status_{resp.status_code}", "fatos_pagespeed": []}
        dados = extrair_metricas_pagespeed(resp.json(), dispositivo=dispositivo)
    except Exception as erro:
        log.debug("pagespeed falhou (%s)", type(erro).__name__)
        return {"ok": False, "pagespeed_erro": type(erro).__name__, "fatos_pagespeed": []}
    finally:
        if proprio:
            cliente.close()

    if usar_cache:
        try:
            gravar_cache("pagespeed", url_validada, dados, opcoes=opcoes_cache, pasta=pasta_cache)
        except OSError:
            pass
    return {**dados, "do_cache_tecnico": False}
