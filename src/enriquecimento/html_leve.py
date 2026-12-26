"""Camada 2 (Raio-X HTML Leve): 1 único GET com proteção anti-SSRF, cache técnico e extração em memória."""

import ipaddress
import logging
import re
import socket
import unicodedata
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

from src.enriquecimento.cache_tecnico import gravar_cache, ler_cache

log = logging.getLogger(__name__)

MAX_BYTES_HTML = 512 * 1024  # 512 KB bastam para head, scripts, links e rodapé
TIMEOUT_HTML = 5.0
MAX_REDIRECTS = 3
USER_AGENT = "VitraBot/0.9 (+local-audit; single-get)"

# Sufixos reservados (RFC 2606 / mDNS / rede local) nunca consultados na internet.
SUFIXOS_BLOQUEADOS = (".localhost", ".local", ".internal", ".example", ".test", ".invalid")
HOSTS_BLOQUEADOS = frozenset({"localhost", "example.com", "example.org", "example.net"})


def _ip_eh_publico(endereco: str) -> bool:
    try:
        ip = ipaddress.ip_address(endereco)
    except ValueError:
        return False
    return bool(
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def url_publica_segura(url: str, resolver=socket.getaddrinfo) -> str | None:
    """Valida a URL contra SSRF: aceita apenas http(s) em host público que resolva para IPs públicos."""
    limpa = (url or "").strip()
    if not limpa:
        return None
    if "://" not in limpa:
        if re.match(r"^[a-z][a-z0-9+.-]*:", limpa, re.IGNORECASE):
            return None  # recusa file:, javascript:, data:, etc.
        limpa = f"https://{limpa}"

    partes = urlparse(limpa)
    if partes.scheme.lower() not in ("http", "https"):
        return None
    if partes.username or partes.password:
        return None
    host = (partes.hostname or "").strip().lower().rstrip(".")
    if not host or "." not in host:
        return None
    if host in HOSTS_BLOQUEADOS or any(host.endswith(sufixo) for sufixo in SUFIXOS_BLOQUEADOS):
        return None

    porta = partes.port
    if porta is not None and porta not in (80, 443):
        return None

    # Se já for IP literal, valida diretamente sem DNS.
    try:
        ipaddress.ip_address(host)
        return limpa if _ip_eh_publico(host) else None
    except ValueError:
        pass

    try:
        infos = resolver(host, porta or (443 if partes.scheme.lower() == "https" else 80), type=socket.SOCK_STREAM)
    except (OSError, socket.gaierror):
        return None

    if not infos:
        return None
    for info in infos:
        ip_resolvido = info[4][0]
        if not _ip_eh_publico(ip_resolvido):
            return None
    return limpa


class _ExtratorEstrutura(HTMLParser):
    """Extrai <title>, primeiro <h1>, meta description e hrefs de links sem dependências externas."""

    def __init__(self) -> None:
        super().__init__()
        self._tag_atual: str | None = None
        self.title_partes: list[str] = []
        self.h1_partes: list[str] = []
        self.tem_meta_description = False
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        mapa = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self._tag_atual = "title"
        elif t == "h1" and not self.h1_partes:
            self._tag_atual = "h1"
        elif t == "meta" and mapa.get("name", "").lower() == "description" and mapa.get("content", "").strip():
            self.tem_meta_description = True
        elif t == "a" and mapa.get("href"):
            self.hrefs.append(mapa["href"].strip())

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == self._tag_atual:
            self._tag_atual = None

    def handle_data(self, data: str) -> None:
        if self._tag_atual == "title":
            self.title_partes.append(data)
        elif self._tag_atual == "h1":
            self.h1_partes.append(data)


def _norm(texto: str) -> str:
    limpo = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", limpo.lower()).strip()


_ASSINATURAS_CMS = (
    ("WordPress", re.compile(r"wp-content|wp-includes|name=[\"']generator[\"'][^>]*wordpress", re.IGNORECASE)),
    ("Wix", re.compile(r"wixstatic\.com|wix\.com/|_wixCIDX|X-Wix-", re.IGNORECASE)),
    ("Shopify", re.compile(r"cdn\.shopify\.com|Shopify\.theme", re.IGNORECASE)),
    ("Nuvemshop", re.compile(r"nuvemshop|tiendanube|d26lpennugtm8s\.cloudfront", re.IGNORECASE)),
    ("Webflow", re.compile(r"data-wf-site|assets\.website-files\.com|webflow", re.IGNORECASE)),
    ("Loja Integrada", re.compile(r"lojaintegrada\.com\.br|cdn\.awsli\.com\.br", re.IGNORECASE)),
    ("Squarespace", re.compile(r"static1\.squarespace\.com|squarespace", re.IGNORECASE)),
)

_ASSINATURAS_CHATBOT = (
    ("Leadster", re.compile(r"leadster|neurolead", re.IGNORECASE)),
    ("JivoChat", re.compile(r"jivosite|jivochat", re.IGNORECASE)),
    ("Tawk.to", re.compile(r"embed\.tawk\.to|tawk\.to", re.IGNORECASE)),
    ("Crisp", re.compile(r"client\.crisp\.chat", re.IGNORECASE)),
    ("RD Station", re.compile(r"d335luupugsy2\.cloudfront\.net|rdstation", re.IGNORECASE)),
    ("Intercom", re.compile(r"widget\.intercom\.io", re.IGNORECASE)),
)

_RE_PIXEL_META = re.compile(r"fbq\s*\(|connect\.facebook\.net|fbevents\.js", re.IGNORECASE)
_RE_GTM = re.compile(r"googletagmanager\.com/gtm\.js|GTM-[A-Z0-9]{4,}", re.IGNORECASE)
_RE_GOOGLE_ADS = re.compile(r"googleadservices\.com/pagead/conversion|\bAW-\d{6,}", re.IGNORECASE)
_RE_GA4 = re.compile(r"gtag\s*\(\s*['\"]config['\"]\s*,\s*['\"]G-[A-Z0-9]+|googletagmanager\.com/gtag/js", re.IGNORECASE)
_RE_TIKTOK = re.compile(r"analytics\.tiktok\.com|ttq\.load\s*\(", re.IGNORECASE)
_RE_LGPD = re.compile(
    r"pol[ií]tica[\s_-]+de[\s_-]+privacidade|/privacidade|/politica|/termos|cookieyes|onetrust|cookiebot|aceitar\s+cookies|lgpd",
    re.IGNORECASE,
)
_RE_PROVA_SOCIAL = re.compile(
    r"depoimento|testemunh|o que (?:nossos )?clientes dizem|avalia[cç][oõ]es de clientes|google-reviews|elfsight",
    re.IGNORECASE,
)
_RE_CONVERSAO_3 = re.compile(
    r"calendly\.com|doctoralia|trinks\.com|avec\.app|agendamento\s+online|agendar\s+(?:hor[aá]rio|consulta|online)"
    r"|checkout|finalizar\s+compra|adicionar\s+ao\s+carrinho|reservar\s+online|card[aá]pio\s+digital|ifood\.com\.br",
    re.IGNORECASE,
)
_RE_CONVERSAO_2 = re.compile(r"wa\.me/|api\.whatsapp\.com|whatsapp\.com/send|chamar\s+no\s+whatsapp", re.IGNORECASE)
_RE_COPYRIGHT_ANO = re.compile(
    r"(?:©|&copy;|copyright|todos\s+os\s+direitos)[^0-9]{0,40}(20[0-3]\d)(?:\s*[-–]\s*(20[0-3]\d))?",
    re.IGNORECASE,
)


def analisar_html(
    html: str,
    url_final: str = "",
    cidade: str = "",
    bairro: str = "",
    ano_atual: int | None = None,
) -> dict:
    """Analisa HTML já baixado em memória e devolve sinais estruturados + lista curta de fatos (sem PII/URLs)."""
    ano_ref = ano_atual or datetime.now(timezone.utc).year
    parser = _ExtratorEstrutura()
    try:
        parser.feed(html)
    except Exception:
        pass

    titulo = " ".join(parser.title_partes).strip()
    h1 = " ".join(parser.h1_partes).strip()
    cabecalho_norm = _norm(f"{titulo} {h1}")
    hrefs_texto = " ".join(parser.hrefs)

    cms = next((nome for nome, padrao in _ASSINATURAS_CMS if padrao.search(html)), None)
    chatbot = next((nome for nome, padrao in _ASSINATURAS_CHATBOT if padrao.search(html)), None)

    tem_meta_pixel = bool(_RE_PIXEL_META.search(html))
    tem_gtm = bool(_RE_GTM.search(html))
    tem_google_ads = bool(_RE_GOOGLE_ADS.search(html))
    tem_ga4 = bool(_RE_GA4.search(html))
    tem_tiktok = bool(_RE_TIKTOK.search(html))

    cidade_n = _norm(cidade)
    bairro_n = _norm(bairro)
    seo_local_ok = bool((cidade_n and cidade_n in cabecalho_norm) or (bairro_n and bairro_n in cabecalho_norm))

    anos = []
    for m in _RE_COPYRIGHT_ANO.finditer(html):
        for grupo in (m.group(1), m.group(2)):
            if grupo:
                val = int(grupo)
                if 2000 <= val <= ano_ref + 1:
                    anos.append(val)
    ano_copyright = max(anos) if anos else None
    site_desatualizado = bool(ano_copyright is not None and ano_copyright <= ano_ref - 2)

    ssl_ok = url_final.lower().startswith("https://")
    tem_lgpd = bool(_RE_LGPD.search(html) or _RE_LGPD.search(hrefs_texto))
    tem_prova_social = bool(_RE_PROVA_SOCIAL.search(html))

    if _RE_CONVERSAO_3.search(html) or _RE_CONVERSAO_3.search(hrefs_texto):
        nivel_conversao = 3
    elif _RE_CONVERSAO_2.search(html) or _RE_CONVERSAO_2.search(hrefs_texto):
        nivel_conversao = 2
    else:
        nivel_conversao = 1

    # Fatos curtos e sem URLs/PII para a Ficha Compacta e painel de detalhe.
    fatos: list[str] = []
    if cms:
        fatos.append(f"CMS: {cms}")
    if not ssl_ok:
        fatos.append("Sem certificado SSL")
    rastreadores = [
        nome
        for nome, ativo in (
            ("Meta Pixel", tem_meta_pixel),
            ("GTM", tem_gtm),
            ("Google Ads", tem_google_ads),
            ("GA4", tem_ga4),
            ("TikTok Pixel", tem_tiktok),
        )
        if ativo
    ]
    if rastreadores:
        fatos.append(f"Rastreamento: {', '.join(rastreadores)}")
    else:
        fatos.append("Sem Pixel/GTM/Ads")

    if chatbot:
        fatos.append(f"Chat: {chatbot}")
    if cidade_n or bairro_n:
        fatos.append("SEO local presente" if seo_local_ok else "Sem cidade/bairro no título")
    if site_desatualizado and ano_copyright:
        fatos.append(f"Copyright {ano_copyright} (desatualizado)")
    if not tem_lgpd:
        fatos.append("Sem aviso LGPD/privacidade")
    if not tem_prova_social:
        fatos.append("Sem depoimentos visíveis")
    rotulo_conv = {1: "Conversão: só formulário/estático", 2: "Conversão: WhatsApp direto", 3: "Conversão: agendamento/checkout"}
    fatos.append(rotulo_conv[nivel_conversao])

    # Extrai até 8 caminhos relativos internos (sem esquema/domínio) para a Camada 3 testar saúde de links sem novo GET.
    host_base = (urlparse(url_final).hostname or "").lower().removeprefix("www.")
    caminhos_internos: list[str] = []
    vistos: set[str] = set()
    for href in parser.hrefs:
        h = (href or "").strip()
        if not h or h.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        p = urlparse(h)
        if p.scheme:
            if p.scheme.lower() not in ("http", "https"):
                continue
            host_h = (p.hostname or "").lower().removeprefix("www.")
            if not host_base or host_h != host_base:
                continue
            caminho = p.path or "/"
        else:
            caminho = p.path if p.path.startswith("/") else f"/{p.path}"
        caminho = caminho.split("#")[0].strip()
        if caminho in ("", "/") or caminho in vistos:
            continue
        if any(caminho.lower().endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".pdf", ".css", ".js")):
            continue
        vistos.add(caminho)
        caminhos_internos.append(caminho)
        if len(caminhos_internos) >= 8:
            break

    return {
        "ok": True,
        "cms": cms,
        "tem_meta_pixel": tem_meta_pixel,
        "tem_gtm": tem_gtm,
        "tem_google_ads": tem_google_ads,
        "tem_ga4": tem_ga4,
        "tem_tiktok_pixel": tem_tiktok,
        "chatbot": chatbot,
        "seo_local_ok": seo_local_ok,
        "tem_meta_description": parser.tem_meta_description,
        "ano_copyright": ano_copyright,
        "site_desatualizado": site_desatualizado,
        "ssl_ok": ssl_ok,
        "tem_lgpd": tem_lgpd,
        "tem_prova_social": tem_prova_social,
        "nivel_conversao": nivel_conversao,
        "caminhos_internos": caminhos_internos,
        "fatos_site": fatos,
    }


def _baixar_html_seguro(
    url_inicial: str,
    timeout: float = TIMEOUT_HTML,
    resolver=socket.getaddrinfo,
    http_client: httpx.Client | None = None,
) -> tuple[str, str]:
    """Faz no máximo 1 download (seguindo até MAX_REDIRECTS validados contra SSRF) limitado a MAX_BYTES_HTML."""
    url_atual = url_publica_segura(url_inicial, resolver=resolver)
    if not url_atual:
        raise ValueError("URL recusada pela validação de segurança")

    proprio = http_client is None
    cliente = http_client or httpx.Client(timeout=timeout, follow_redirects=False, headers={"User-Agent": USER_AGENT})
    try:
        for _ in range(MAX_REDIRECTS + 1):
            with cliente.stream("GET", url_atual) as resp:
                if resp.status_code in (301, 302, 303, 307, 308):
                    destino = resp.headers.get("location")
                    if not destino:
                        raise ValueError("Redirecionamento sem destino")
                    proxima = urljoin(url_atual, destino)
                    url_validada = url_publica_segura(proxima, resolver=resolver)
                    if not url_validada:
                        raise ValueError("Redirecionamento recusado pela validação de segurança")
                    url_atual = url_validada
                    continue

                if resp.status_code >= 400:
                    raise httpx.HTTPStatusError(f"HTTP {resp.status_code}", request=resp.request, response=resp)

                chunks = []
                lidos = 0
                for pedaco in resp.iter_bytes():
                    restante = MAX_BYTES_HTML - lidos
                    if restante <= 0:
                        break
                    chunks.append(pedaco[:restante])
                    lidos += min(len(pedaco), restante)
                    if lidos >= MAX_BYTES_HTML:
                        break
                codificacao = resp.encoding or "utf-8"
                texto = b"".join(chunks).decode(codificacao, errors="replace")
                return texto, str(resp.url)
        raise ValueError("Muitos redirecionamentos")
    finally:
        if proprio:
            cliente.close()


def enriquecer_site_html(
    url: str,
    cidade: str = "",
    bairro: str = "",
    usar_cache: bool = True,
    pasta_cache: Path | None = None,
    resolver=socket.getaddrinfo,
    http_client: httpx.Client | None = None,
) -> dict:
    """Baixa a home do site (1 GET, timeout 5s) e devolve sinais técnicos, usando cache local de 10 dias."""
    if not url or not url.strip():
        return {"ok": False, "html_erro": "sem_url", "fatos_site": []}

    opcoes_cache = {"cidade": _norm(cidade), "bairro": _norm(bairro)}
    if usar_cache:
        em_cache = ler_cache("html_leve", url, opcoes=opcoes_cache, pasta=pasta_cache)
        if em_cache is not None:
            return {**em_cache, "do_cache_tecnico": True}

    try:
        html, url_final = _baixar_html_seguro(url, resolver=resolver, http_client=http_client)
        resultado = analisar_html(html, url_final=url_final, cidade=cidade, bairro=bairro)
    except Exception as erro:
        log.debug("html_leve falhou (%s): %s", type(erro).__name__, erro)
        return {"ok": False, "html_erro": type(erro).__name__, "fatos_site": []}

    if usar_cache:
        try:
            gravar_cache("html_leve", url, resultado, opcoes=opcoes_cache, pasta=pasta_cache)
        except OSError:
            pass
    return {**resultado, "do_cache_tecnico": False}
