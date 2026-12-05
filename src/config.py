"""Único arquivo que lê o provedor, o modelo e a chave. O llm.py lê esses valores só daqui."""

import os

from dotenv import load_dotenv

load_dotenv()  # lê o arquivo .env da pasta do projeto

VERSAO = "0.9.0"
PROVEDOR = "groq"
MODELO = os.getenv("LLM_MODELO", "openai/gpt-oss-120b")
VERSAO_PROMPT = os.getenv("LLM_VERSAO_PROMPT", "v4")  # v4 mantém as 5 regras da v3 e devolve diagnóstico estruturado para prospecção


def tem_chave() -> bool:
    """Diz se há uma chave no .env, sem revelar a chave."""
    return bool(os.getenv("GROQ_API_KEY", "").strip())


def chave_da_llm() -> str:
    """Devolve a chave do provedor. A chave vem só do .env, nunca do código."""
    chave = os.getenv("GROQ_API_KEY", "").strip()
    if not chave:
        raise RuntimeError("A variável GROQ_API_KEY está vazia. Cole a chave no arquivo .env da pasta do projeto.")
    return chave
