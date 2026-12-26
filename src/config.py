"""Único arquivo que lê o provedor, o modelo e a chave. O llm.py lê esses valores só daqui."""

import os

from dotenv import load_dotenv

load_dotenv()  # lê o arquivo .env da pasta do projeto

VERSAO = "1.0.0"
PROVEDOR = "groq"
MODELO = os.getenv("LLM_MODELO", "openai/gpt-oss-120b")
MODELO_FALLBACK = os.getenv("LLM_MODELO_FALLBACK", "").strip()
VERSAO_PROMPT = os.getenv("LLM_VERSAO_PROMPT", "v4")  # v4 é padrão unitário; v5 (lote Normal) e v6 (Profundo) na tela

LIMITES_MODO = {
    "rapido": None,  # 1.000+ leads offline sem custo
    "normal": 300,  # Web leve + IA otimizada em lotes de 5
    "profundo": 60,  # Triagem automática Top 60 via Camada 1 + lotes de 3
}

TOKENS_MEDIOS_POR_LEAD = {
    "v6": 520,  # dossiê profundo + 3 variações de abordagem em lotes de 3
    "v5": 310,  # ficha compacta + lote de 5 + chaves curtas
    "v4": 780,  # unitário JSON completo
    "v3": 680,
    "v2": 620,
}

PERSONAS_VENDEDOR = [
    {
        "id": "sites_lp",
        "nome": "Sites e Landing Pages",
        "resumo": "Criação ou modernização de sites institucionais e páginas de conversão.",
        "instrucao": (
            "Você avalia leads para um vendedor de criação ou modernização de sites e landing pages "
            "para negócios locais. Destaque ausência de site próprio, lentidão, falta de SSL/LGPD, "
            "site desatualizado ou conversão fraca."
        ),
    },
    {
        "id": "whatsapp_automacao",
        "nome": "Automação de WhatsApp",
        "resumo": "Fluxos automáticos, chatbots e atendimento rápido pelo WhatsApp.",
        "instrucao": (
            "Você avalia leads para um especialista em automação de WhatsApp, atendimento rápido e "
            "agendamento automatizado. Destaque empresas com boa tração no Maps e WhatsApp ativo, mas "
            "sem chatbot, sem agendamento online ou com fluxo manual."
        ),
    },
    {
        "id": "trafego_seo",
        "nome": "Tráfego Pago e SEO Local",
        "resumo": "Anúncios (Meta/Google Ads), rastreamento e posicionamento local no Google.",
        "instrucao": (
            "Você avalia leads para um gestor de tráfego pago e SEO local. Destaque ausência de Meta "
            "Pixel, GTM ou Google Ads, falta de cidade/bairro no título do site, nota abaixo da média "
            "do bairro ou potencial de capturar buscas locais."
        ),
    },
    {
        "id": "sistemas",
        "nome": "Sistemas e Agendamento",
        "resumo": "Sistemas sob medida, reservas online, catálogos e integrações.",
        "instrucao": (
            "Você avalia leads para um desenvolvedor de sistemas web, agendamento online e fluxos "
            "digitais. Destaque negócios com alto volume de avaliações que ainda dependem de contato "
            "manual sem agendamento ou checkout online."
        ),
    },
]

PERSONAS_VALIDAS = tuple(p["id"] for p in PERSONAS_VENDEDOR)

MODOS_ANALISE = [
    {
        "id": "rapido",
        "classificador": "regras",
        "nome": "Rápido",
        "selo": "Offline · grátis",
        "resumo": "Regras + benchmarking local e detector de redes em memória. Sem chave e sem custo.",
        "disponivel": True,
        "exige_chave": False,
        "limite_leads": LIMITES_MODO["rapido"],
    },
    {
        "id": "normal",
        "classificador": "llm",
        "nome": "Normal",
        "selo": "IA + Web",
        "resumo": "Raio-X HTML, PageSpeed opcional, pré-filtro de economia e IA em lotes (até 300 leads).",
        "disponivel": True,
        "exige_chave": True,
        "limite_leads": LIMITES_MODO["normal"],
    },
    {
        "id": "profundo",
        "classificador": "profundo",
        "nome": "Profundo",
        "selo": "Top 60 · Dossiê",
        "resumo": "Top 60 leads com DNS MX/NS, PageSpeed + print mobile, 3 abordagens (incl. áudio 30s) e Mini-Auditoria.",
        "disponivel": True,
        "exige_chave": True,
        "limite_leads": LIMITES_MODO["profundo"],
    },
]


def instrucao_persona(persona_id: str) -> str:
    """Devolve a instrução de foco comercial correspondente à persona selecionada."""
    for p in PERSONAS_VENDEDOR:
        if p["id"] == persona_id:
            return p["instrucao"]
    return PERSONAS_VENDEDOR[0]["instrucao"]


def resolver_classificador(modo: str) -> str:
    """Converte o modo da interface (rapido/normal/profundo) para o motor interno (regras/llm/profundo)."""
    if modo in ("rapido", "regras"):
        return "regras"
    if modo in ("normal", "llm"):
        return "llm"
    if modo == "profundo":
        return "profundo"
    raise ValueError(f"Modo de análise desconhecido: {modo}")


def tem_chave() -> bool:
    """Diz se há uma chave no .env, sem revelar a chave."""
    return bool(os.getenv("GROQ_API_KEY", "").strip())


def tem_chave_pagespeed() -> bool:
    """Diz se há uma chave do PageSpeed Insights no .env, sem revelar a chave."""
    return bool(os.getenv("PAGESPEED_API_KEY", "").strip())


def chave_pagespeed() -> str:
    """Devolve a chave do PageSpeed Insights do .env, ou string vazia se opcional/ausente."""
    return os.getenv("PAGESPEED_API_KEY", "").strip()


def chave_da_llm() -> str:
    """Devolve a chave do provedor. A chave vem só do .env, nunca do código."""
    chave = os.getenv("GROQ_API_KEY", "").strip()
    if not chave:
        raise RuntimeError("A variável GROQ_API_KEY está vazia. Cole a chave no arquivo .env da pasta do projeto.")
    return chave
