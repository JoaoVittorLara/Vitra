"""Camada 3 (Modo Profundo): Inspetor de DNS (MX/NS via dnspython), saúde de links internos e /wp-json."""

import logging
import re
import socket
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import dns.resolver
import httpx

from src.enriquecimento.cache_tecnico import gravar_cache, ler_cache
from src.enriquecimento.html_leve import USER_AGENT, url_publica_segura
from src.enriquecimento.pipeline import enriquecer_camada2

log = logging.getLogger(__name__)

TIMEOUT_DNS = 3.0
TIMEOUT_LINK = 4.0
MAX_LINKS_TESTAR = 3

_PROVEDORES_NS = (
    ("Cloudflare", ("cloudflare.com",)),
    ("AWS Route53", ("awsdns-",)),
    ("Registro.br", ("dns.br", "registro.br")),
    ("Hostinger", ("dns-parking.com", "hostinger.")),
    ("Locaweb", ("locaweb.com.br",)),
    ("KingHost", ("kinghost.com.br", "uni5.net")),
    ("GoDaddy", ("domaincontrol.com",)),
    ("Wix", ("wixdns.net",)),
    ("Shopify", ("shopify.com",)),
    ("Google Cloud DNS", ("googledomains.com", "ns-cloud-")),
    ("HostGator", ("hostgator.",)),
    ("DigitalOcean", ("digitalocean.com",)),
)

_PROVEDORES_MX = (
    ("Google Workspace", ("google.com", "googlemail.com", "aspmx.l.google")),
    ("Microsoft 365", ("outlook.com", "protection.outlook.com")),
    ("Zoho Mail", ("zoho.com", "zoho.eu")),
    ("Hostinger/Titan", ("titan.email", "hostinger.com")),
    ("Locaweb", ("locaweb.com.br",)),
    ("UOL Host", ("uol.com.br", "uhserver.com")),
    ("KingHost", ("kinghost.com.br", "uni5.net")),
    ("HostGator", ("hostgator.",)),
    ("Proton Mail", ("protonmail.ch",)),
)

_PALAVRAS_LINK_CONVERSAO = (
    "agend", "contato", "contact", "orcamento", "reserv", "consult", "servi", "loja", "shop", "preco", "plano", "sobre",
)  # fmt: skip


def _identificar_provedor(registros: list[str], tabela: tuple[tuple[str, tuple[str, ...]], ...]) -> str | None:
    texto = " ".join(r.lower() for r in registros)
    for nome, assinaturas in tabela:
        if any(ass in texto for ass in assinaturas):
            return nome
    return None


def _dominio_raiz(url_validada: str) -> str:
    host = (urlparse(url_validada).hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host


def inspecionar_dns(
    url: str,
    usar_cache: bool = True,
    pasta_cache: Path | None = None,
    resolver=socket.getaddrinfo,
    dns_resolver=None,
) -> dict:
    """Inspeciona registros NS e MX via dnspython com cache de 10 dias e proteção anti-SSRF."""
    url_validada = url_publica_segura(url, resolver=resolver)
    if not url_validada:
        return {"ok": False, "dns_erro": "url_recusada", "fatos_dns": []}

    dominio = _dominio_raiz(url_validada)
    if not dominio:
        return {"ok": False, "dns_erro": "sem_dominio", "fatos_dns": []}

    if usar_cache:
        em_cache = ler_cache("dns", dominio, pasta=pasta_cache)
        if em_cache is not None:
            return {**em_cache, "do_cache_tecnico": True}

    res_dns = dns_resolver
    if res_dns is None:
        res_dns = dns.resolver.Resolver()
        res_dns.timeout = 2.0
        res_dns.lifetime = TIMEOUT_DNS

    registros_ns: list[str] = []
    registros_mx: list[str] = []
    try:
        for rdata in res_dns.resolve(dominio, "NS"):
            registros_ns.append(str(rdata).rstrip(".").lower())
    except Exception:
        pass

    try:
        for rdata in res_dns.resolve(dominio, "MX"):
            alvo = str(getattr(rdata, "exchange", rdata)).rstrip(".").lower()
            if alvo:
                registros_mx.append(alvo)
    except Exception:
        pass

    if not registros_ns and not registros_mx:
        return {"ok": False, "dns_erro": "sem_registros", "fatos_dns": []}

    provedor_ns = _identificar_provedor(registros_ns, _PROVEDORES_NS) or ("Outro NS" if registros_ns else None)
    tem_mx = bool(registros_mx)
    provedor_mx = _identificar_provedor(registros_mx, _PROVEDORES_MX) or ("E-mail próprio" if tem_mx else None)

    fatos: list[str] = []
    if provedor_ns and provedor_ns != "Outro NS":
        fatos.append(f"DNS: {provedor_ns}")
    if tem_mx and provedor_mx:
        fatos.append(f"E-mail MX: {provedor_mx}")
    else:
        fatos.append("Sem registro MX corporativo")

    resultado = {
        "ok": True,
        "dns_provedor_ns": provedor_ns,
        "dns_provedor_mx": provedor_mx,
        "tem_email_corporativo_mx": tem_mx,
        "fatos_dns": fatos,
    }
    if usar_cache:
        try:
            gravar_cache("dns", dominio, resultado, pasta=pasta_cache)
        except OSError:
            pass
    return {**resultado, "do_cache_tecnico": False}


def _priorizar_caminhos(caminhos: list[str], limite: int = MAX_LINKS_TESTAR) -> list[str]:
    prioritarios = [c for c in caminhos if any(p in c.lower() for p in _PALAVRAS_LINK_CONVERSAO)]
    outros = [c for c in caminhos if c not in prioritarios]
    return (prioritarios + outros)[:limite]


def verificar_saude_links(
    url_base: str,
    caminhos_internos: list[str] | None,
    usar_cache: bool = True,
    pasta_cache: Path | None = None,
    resolver=socket.getaddrinfo,
    http_client: httpx.Client | None = None,
) -> dict:
    """Testa até 3 links internos de conversão/contato no mesmo domínio (evita Instagram/WhatsApp 403)."""
    url_validada = url_publica_segura(url_base, resolver=resolver)
    if not url_validada or not caminhos_internos:
        return {"ok": False, "links_testados": 0, "links_quebrados": 0, "fatos_links": []}

    alvos = _priorizar_caminhos(list(caminhos_internos), MAX_LINKS_TESTAR)
    if not alvos:
        return {"ok": False, "links_testados": 0, "links_quebrados": 0, "fatos_links": []}

    opcoes_cache = {"alvos": alvos}
    if usar_cache:
        em_cache = ler_cache("saude_links", url_validada, opcoes=opcoes_cache, pasta=pasta_cache)
        if em_cache is not None:
            return {**em_cache, "do_cache_tecnico": True}

    host_base = _dominio_raiz(url_validada)
    proprio = http_client is None
    cliente = http_client or httpx.Client(timeout=TIMEOUT_LINK, follow_redirects=False, headers={"User-Agent": USER_AGENT})
    testados = 0
    quebrados = 0
    try:
        for caminho in alvos:
            destino = urljoin(url_validada.rstrip("/") + "/", caminho.lstrip("/"))
            seguro = url_publica_segura(destino, resolver=resolver)
            if not seguro or _dominio_raiz(seguro) != host_base:
                continue
            testados += 1
            try:
                resp = cliente.head(seguro)
                if resp.status_code == 405:
                    with cliente.stream("GET", seguro) as resp_get:
                        status = resp_get.status_code
                else:
                    status = resp.status_code
                if status >= 400:
                    quebrados += 1
            except httpx.HTTPError:
                quebrados += 1
    finally:
        if proprio:
            cliente.close()

    fatos: list[str] = []
    if quebrados > 0:
        fatos.append(f"{quebrados} {'link interno quebrado' if quebrados == 1 else 'links internos quebrados'}")
    elif testados > 0:
        fatos.append(f"Links internos saudáveis ({testados} testados)")

    resultado = {
        "ok": testados > 0,
        "links_testados": testados,
        "links_quebrados": quebrados,
        "fatos_links": fatos,
    }
    if usar_cache and testados > 0:
        try:
            gravar_cache("saude_links", url_validada, resultado, opcoes=opcoes_cache, pasta=pasta_cache)
        except OSError:
            pass
    return {**resultado, "do_cache_tecnico": False}


def verificar_wordpress_posts(
    url_base: str,
    cms: str | None,
    usar_cache: bool = True,
    pasta_cache: Path | None = None,
    resolver=socket.getaddrinfo,
    http_client: httpx.Client | None = None,
    ano_atual: int | None = None,
) -> dict:
    """Consulta /wp-json/wp/v2/posts?per_page=1 apenas em sites WordPress para detectar blog abandonado."""
    if cms != "WordPress":
        return {"ok": False, "wp_ultimo_post_ano": None, "wp_blog_abandonado": False, "fatos_wp": []}

    url_validada = url_publica_segura(url_base, resolver=resolver)
    if not url_validada:
        return {"ok": False, "wp_ultimo_post_ano": None, "wp_blog_abandonado": False, "fatos_wp": []}

    if usar_cache:
        em_cache = ler_cache("wp_posts", url_validada, pasta=pasta_cache)
        if em_cache is not None:
            return {**em_cache, "do_cache_tecnico": True}

    endpoint = urljoin(url_validada.rstrip("/") + "/", "wp-json/wp/v2/posts?per_page=1&_fields=date")
    proprio = http_client is None
    cliente = http_client or httpx.Client(timeout=TIMEOUT_LINK, follow_redirects=False, headers={"User-Agent": USER_AGENT})
    try:
        resp = cliente.get(endpoint)
        if resp.status_code != 200:
            return {"ok": False, "wp_ultimo_post_ano": None, "wp_blog_abandonado": False, "fatos_wp": []}
        dados = resp.json()
        if not isinstance(dados, list) or not dados or not isinstance(dados[0], dict):
            return {"ok": False, "wp_ultimo_post_ano": None, "wp_blog_abandonado": False, "fatos_wp": []}
        data_str = str(dados[0].get("date") or "")
        m = re.match(r"^(20[0-3]\d)-", data_str)
        if not m:
            return {"ok": False, "wp_ultimo_post_ano": None, "wp_blog_abandonado": False, "fatos_wp": []}
        ano_post = int(m.group(1))
    except Exception:
        return {"ok": False, "wp_ultimo_post_ano": None, "wp_blog_abandonado": False, "fatos_wp": []}
    finally:
        if proprio:
            cliente.close()

    ano_ref = ano_atual or datetime.now(timezone.utc).year
    abandonado = ano_post <= ano_ref - 2
    fatos = [f"Blog WordPress sem posts desde {ano_post}"] if abandonado else [f"WordPress atualizado em {ano_post}"]
    resultado = {
        "ok": True,
        "wp_ultimo_post_ano": ano_post,
        "wp_blog_abandonado": abandonado,
        "fatos_wp": fatos,
    }
    if usar_cache:
        try:
            gravar_cache("wp_posts", url_validada, resultado, pasta=pasta_cache)
        except OSError:
            pass
    return {**resultado, "do_cache_tecnico": False}


def enriquecer_camada3(
    lead: dict,
    site_url: str | None = None,
    *,
    usar_html: bool = True,
    usar_pagespeed: bool = True,
    usar_dns: bool = True,
    usar_saude_links: bool = True,
    dispositivo_pagespeed: str = "mobile",
    categorias_pagespeed: tuple[str, ...] | list[str] = ("performance", "seo"),
    chave_pagespeed: str = "",
    usar_cache: bool = True,
    pasta_cache_tecnico: Path | None = None,
    resolver=socket.getaddrinfo,
    dns_resolver=None,
    http_client: httpx.Client | None = None,
) -> dict:
    """Executa a Camada 3 (herança da Camada 2 + DNS MX/NS + Saúde de links internos + /wp-json)."""
    base = enriquecer_camada2(
        lead,
        site_url,
        usar_html=usar_html,
        usar_pagespeed=usar_pagespeed,
        dispositivo_pagespeed=dispositivo_pagespeed,
        categorias_pagespeed=categorias_pagespeed,
        chave_pagespeed=chave_pagespeed,
        usar_cache=usar_cache,
        pasta_cache_tecnico=pasta_cache_tecnico,
        resolver=resolver,
        http_client=http_client,
    )

    site_proprio = bool(lead.get("tem_site")) and not bool(lead.get("site_so_rede_social"))
    url_limpa = (site_url or "").strip()
    if not site_proprio or not url_limpa:
        return base

    fatos = list(base.get("fatos") or [])
    resumo = dict(base.get("resumo_tecnico") or {})
    html_res = base.get("html") or {}

    dns_res = None
    if usar_dns:
        dns_res = inspecionar_dns(
            url_limpa,
            usar_cache=usar_cache,
            pasta_cache=pasta_cache_tecnico,
            resolver=resolver,
            dns_resolver=dns_resolver,
        )
        if dns_res.get("ok"):
            fatos.extend(dns_res.get("fatos_dns") or [])
            resumo.update(
                {
                    "dns_provedor_ns": dns_res.get("dns_provedor_ns"),
                    "dns_provedor_mx": dns_res.get("dns_provedor_mx"),
                    "tem_email_corporativo_mx": dns_res.get("tem_email_corporativo_mx"),
                }
            )

    links_res = None
    wp_res = None
    if usar_saude_links:
        links_res = verificar_saude_links(
            url_limpa,
            html_res.get("caminhos_internos") or [],
            usar_cache=usar_cache,
            pasta_cache=pasta_cache_tecnico,
            resolver=resolver,
            http_client=http_client,
        )
        if links_res.get("ok"):
            fatos.extend(links_res.get("fatos_links") or [])
            resumo.update(
                {
                    "links_testados": links_res.get("links_testados"),
                    "links_quebrados": links_res.get("links_quebrados"),
                }
            )

        wp_res = verificar_wordpress_posts(
            url_limpa,
            html_res.get("cms"),
            usar_cache=usar_cache,
            pasta_cache=pasta_cache_tecnico,
            resolver=resolver,
            http_client=http_client,
        )
        if wp_res.get("ok"):
            fatos.extend(wp_res.get("fatos_wp") or [])
            resumo["wp_ultimo_post_ano"] = wp_res.get("wp_ultimo_post_ano")
            if wp_res.get("wp_blog_abandonado"):
                resumo["site_desatualizado"] = True

    return {
        **base,
        "dns": dns_res,
        "links": links_res,
        "wp": wp_res,
        "resumo_tecnico": resumo or None,
        "fatos": fatos,
    }
