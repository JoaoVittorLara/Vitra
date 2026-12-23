"""Único arquivo que lê o provedor, o modelo e a chave. O llm.py lê esses valores só daqui."""

import os

from dotenv import load_dotenv

load_dotenv()  # lê o arquivo .env da pasta do projeto

VERSAO = "0.9.8"
PROVEDOR = "groq"
MODELO = os.getenv("LLM_MODELO", "openai/gpt-oss-120b")
VERSAO_PROMPT = os.getenv("LLM_VERSAO_PROMPT", "v4")  # v4 mantém as 5 regras da v3 e devolve diagnóstico estruturado para prospecção

MODOS_ANALISE = [
    {
        "id": "rapido",
        "classificador": "regras",
        "nome": "Rápido",
        "selo": "Offline · grátis",
        "resumo": "Regras em código, sem chave e sem custo. Ideal para listas de 1.000+ leads.",
        "disponivel": True,
        "exige_chave": False,
    },
    {
        "id": "normal",
        "classificador": "llm",
        "nome": "Normal",
        "selo": "IA",
        "resumo": "Diagnóstico completo com IA (+ PageSpeed em breve): motivo, lacunas e abordagem.",
        "disponivel": True,
        "exige_chave": True,
    },
    {
        "id": "profundo",
        "classificador": None,
        "nome": "Profundo",
        "selo": "Em breve",
        "resumo": "Análise comercial aprofundada. Será definida na próxima etapa.",
        "disponivel": False,
        "exige_chave": True,
    },
]


def resolver_classificador(modo: str) -> str:
    """Converte o modo da interface (rapido/normal) para o classificador interno (regras/llm)."""
    if modo in ("rapido", "regras"):
        return "regras"
    if modo in ("normal", "llm"):
        return "llm"
    if modo == "profundo":
        raise ValueError("O modo Profundo ainda está em desenvolvimento. Use o modo Rápido ou Normal.")
    raise ValueError(f"Modo de análise desconhecido: {modo}")


def tem_chave() -> bool:
    """Diz se há uma chave no .env, sem revelar a chave."""
    return bool(os.getenv("GROQ_API_KEY", "").strip())


def tem_chave_pagespeed() -> bool:
    """Diz se há uma chave do PageSpeed Insights no .env, sem revelar a chave."""
    return bool(os.getenv("PAGESPEED_API_KEY", "").strip())


def chave_da_llm() -> str:
    """Devolve a chave do provedor. A chave vem só do .env, nunca do código."""
    chave = os.getenv("GROQ_API_KEY", "").strip()
    if not chave:
        raise RuntimeError("A variável GROQ_API_KEY está vazia. Cole a chave no arquivo .env da pasta do projeto.")
    return chave
