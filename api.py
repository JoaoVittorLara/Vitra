"""API da interface: recebe o CSV, chama as funções de src/ e devolve o ranking.

Não há regra de classificação aqui. Para abrir a tela: python api.py
"""

import io
import json
import socket
import threading
import urllib.request
import webbrowser
from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Literal

import pandas as pd
import uvicorn
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from src import config, historico, llm
from src.cli import ranquear_em_etapas
from src.load import COLUNAS, PRESENCA, carregar_leads

RAIZ = Path(__file__).parent
LIMITE_BYTES = 5 * 1024 * 1024  # um CSV do Prospecta com milhares de leads fica bem abaixo de 5 MB
ENDERECO, PORTA = "127.0.0.1", 8000  # só esta máquina acessa o servidor

app = FastAPI(title="Vitra", version=config.VERSAO)


@app.middleware("http")
async def sem_cache_na_tela(request, call_next):
    """Impede o navegador de guardar HTML, CSS, JS e SVG locais em cache e misturar versões."""
    sem_cache = request.url.path == "/" or request.url.path.endswith((".html", ".css", ".js", ".svg"))
    if sem_cache:
        request.scope["headers"] = [
            (k, v) for k, v in request.scope.get("headers", []) if k.lower() not in (b"if-none-match", b"if-modified-since")
        ]
    response = await call_next(request)
    if sem_cache:
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        for cab in ("etag", "last-modified"):
            if cab in response.headers:
                del response.headers[cab]
    return response


class Info(BaseModel):
    """O que a tela precisa saber para explicar o processo. Nunca inclui a chave."""

    versao: str
    modelo: str
    versao_prompt: str
    chave_no_env: bool
    pedidos_por_dia: int = 1000
    tokens_por_minuto: int = 8000
    campos_para_llm: list[str]  # nomes dos campos que a LLM recebe
    colunas_enviadas: list[str]  # colunas do CSV cujo valor vai à LLM
    colunas_sim_ou_nao: list[str]  # colunas do CSV que viram só "tem" ou "não tem"


class Evento(BaseModel):
    """Uma linha da resposta de /classificar: progresso, ranking final ou erro."""

    feitos: int | None = None
    total: int | None = None
    do_cache: bool | None = None
    ranking: list[dict] | None = None
    historico_id: str | None = None  # None quando o histórico não pôde ser gravado
    erro: str | None = None


def leads_do_envio(arquivo: UploadFile) -> pd.DataFrame:
    """Valida o arquivo enviado antes de qualquer classificação."""
    conteudo = arquivo.file.read(LIMITE_BYTES + 1)
    if len(conteudo) > LIMITE_BYTES:
        raise HTTPException(413, f"O arquivo passa de {LIMITE_BYTES // (1024 * 1024)} MB. Divida o CSV em partes menores.")

    memoria = io.BytesIO(conteudo)
    memoria.name = arquivo.filename or "arquivo enviado"
    try:
        leads = carregar_leads(memoria)
    except (ValueError, pd.errors.ParserError) as erro:  # inclui arquivo que não é UTF-8
        raise HTTPException(400, str(erro)) from erro
    if leads.empty:
        raise HTTPException(400, "O CSV não tem nenhum lead.")
    return leads


def mensagem_de_erro(erro: Exception) -> str:
    """Troca o erro técnico por uma frase que diz o que fazer. Nunca repete o texto bruto da API."""
    if isinstance(erro, RuntimeError):  # chave ausente: a mensagem é do próprio projeto
        return f"{erro} Ou cole a chave no campo da tela, ou use o modo regras."
    codigo = getattr(erro, "status_code", None)
    if codigo == 401:
        return "A chave foi recusada pelo provedor. Confira a chave e tente de novo."
    if codigo == 429:
        return "O limite da chave foi atingido. Os leads já classificados estão no cache. Espere e classifique de novo."
    return f"A classificação parou ({type(erro).__name__}). Os leads já classificados estão no cache. Tente de novo."


@app.get("/api/info")
def info() -> Info:
    return Info(
        versao=config.VERSAO,
        modelo=config.MODELO,
        versao_prompt=config.VERSAO_PROMPT,
        chave_no_env=config.tem_chave(),
        campos_para_llm=llm.CAMPOS_PARA_LLM,
        colunas_enviadas=[coluna for coluna, campo in COLUNAS.items() if campo in llm.CAMPOS_PARA_LLM],
        colunas_sim_ou_nao=list(PRESENCA),
    )


@app.get("/api/exemplo")
def exemplo() -> FileResponse:
    """Os 30 leads fictícios, para testar a tela sem um CSV real."""
    return FileResponse(RAIZ / "data" / "leads_ficticios.csv", media_type="text/csv", filename="leads_ficticios.csv")


@app.post("/classificar")
def classificar(
    leads: Annotated[pd.DataFrame, Depends(leads_do_envio)],
    arquivo: Annotated[UploadFile, File()],
    classificador: Annotated[Literal["llm", "regras"], Form()] = "llm",
    chave: Annotated[str, Form()] = "",
) -> Iterable[Evento]:
    """Classifica os leads e responde em JSON Lines: uma linha por lead e, no fim, o ranking."""
    # A chave da tela vale só para este pedido. Ela não é gravada, registrada em log nem devolvida.
    cliente = llm.cliente_com_chave(chave.strip()) if chave.strip() else None
    try:
        for etapa in ranquear_em_etapas(leads, classificador, cliente):
            if "ranking" in etapa:
                # to_json troca NaN por null e os tipos do pandas por tipos do JSON
                ranking = json.loads(etapa["ranking"].to_json(orient="records"))
                yield Evento(ranking=ranking, historico_id=gravar_no_historico(ranking, arquivo.filename, classificador))
            else:
                yield Evento(**etapa)
    except Exception as erro:  # a resposta já começou: o erro vai como a última linha
        yield Evento(erro=mensagem_de_erro(erro))


def gravar_no_historico(ranking: list[dict], nome: str | None, classificador: str) -> str | None:
    """Grava a análise. Se o disco falhar, o ranking ainda chega à tela: só o histórico fica sem ela."""
    llm_usada = classificador == "llm"
    try:
        return historico.salvar(
            ranking,
            nome or "arquivo enviado",
            classificador,
            modelo=config.MODELO if llm_usada else None,
            versao_prompt=config.VERSAO_PROMPT if llm_usada else None,
        )
    except OSError:
        return None


@app.get("/api/painel")
def painel() -> dict:
    """Os números do dashboard, somados sobre todas as análises gravadas."""
    return historico.painel()


@app.get("/api/historico")
def lista_do_historico() -> list[dict]:
    """Um resumo por análise, da mais nova para a mais antiga."""
    return historico.listar()


@app.get("/api/historico/{id_analise}")
def analise_do_historico(id_analise: str) -> dict:
    analise = historico.abrir(id_analise)
    if analise is None:
        raise HTTPException(404, "Análise não encontrada no histórico.")
    return analise


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> FileResponse:
    """Ícone oficial do Vitra para a aba do navegador."""
    return FileResponse(RAIZ / "web" / "assets" / "favicon.png", media_type="image/png")


# Por último: a tela. As rotas acima têm prioridade sobre os arquivos de web/.
app.frontend("/", directory=RAIZ / "web")


def vitra_ativo(porta: int) -> bool:
    """Confere se já há uma instância do Vitra respondendo nesta porta em 127.0.0.1."""
    try:
        with urllib.request.urlopen(f"http://{ENDERECO}:{porta}/api/info", timeout=0.5) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
        return resp.status == 200 and "campos_para_llm" in dados
    except (OSError, ValueError):
        return False


def porta_livre(porta: int) -> bool:
    """Testa se a porta está livre em 127.0.0.1 (sem SO_REUSEADDR para detecção fiel no Windows)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((ENDERECO, porta))
            return True
        except OSError:
            return False


def escolher_porta(inicial: int = PORTA, tentativas: int = 10) -> int | None:
    """Devolve a primeira porta livre em 127.0.0.1 a partir de `inicial`, ou None."""
    for porta in range(inicial, inicial + tentativas):
        if porta_livre(porta):
            return porta
    return None


if __name__ == "__main__":
    if not porta_livre(PORTA) and vitra_ativo(PORTA):
        base = f"http://{ENDERECO}:{PORTA}"
        print(f"O Vitra v{config.VERSAO} já está aberto em {base}. Abrindo no navegador...")
        webbrowser.open(f"{base}/?v={config.VERSAO}")
    else:
        porta = escolher_porta()
        if porta is None:
            print(f"As portas {PORTA} a {PORTA + 9} estão ocupadas. Feche outro servidor local e tente de novo.")
        else:
            base = f"http://{ENDERECO}:{porta}"
            if porta != PORTA:
                print(f"A porta {PORTA} está em uso por outro programa. Abrindo o Vitra v{config.VERSAO} em {base} ...")
            else:
                print(f"Abrindo o Vitra v{config.VERSAO} em {base} ...")
            threading.Timer(1.5, webbrowser.open, [f"{base}/?v={config.VERSAO}"]).start()
            uvicorn.run(app, host=ENDERECO, port=porta)
