"""API da interface: recebe o CSV, chama as funções de src/ e devolve o ranking.

Não há regra de classificação aqui. Para abrir a tela: python api.py
"""

import io
import json
import logging
import socket
import threading
import time
import urllib.request
import webbrowser
from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Literal

import pandas as pd
import uvicorn
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from src import config, historico, llm
from src.auditoria import gerar_html_auditoria
from src.cli import ranquear_em_etapas
from src.enriquecimento.pagespeed import CATEGORIAS_VALIDAS, DISPOSITIVOS_VALIDOS
from src.load import (
    COLUNAS,
    PRESENCA,
    carregar_leads,
    extrair_contatos_locais,
    extrair_emails_para_sinal,
    inspecionar_csv,
)

RAIZ = Path(__file__).parent
log = logging.getLogger(__name__)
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
    chave_pagespeed_no_env: bool = False
    pedidos_por_dia: int = 1000
    tokens_por_minuto: int = 8000
    campos_para_llm: list[str]
    colunas_enviadas: list[str]
    colunas_sim_ou_nao: list[str]
    modos: list[dict]
    prompts_disponiveis: list[str] = list(llm.PROMPTS_DISPONIVEIS)
    personas: list[dict] = []
    limites_modo: dict[str, int | None] = {}
    tokens_medios_por_lead: dict[str, int] = {}


class Evento(BaseModel):
    """Uma linha da resposta de /classificar: progresso, ranking final ou erro."""

    feitos: int | None = None
    total: int | None = None
    do_cache: bool | None = None
    lead_atual: dict | None = None
    economizados_regras: int | None = None
    economizados_saturado: int | None = None
    economizados_triagem: int | None = None
    fase: str | None = None
    ranking: list[dict] | None = None
    historico_id: str | None = None
    duracao_segundos: float | None = None
    erro: str | None = None


class OpcoesLlm(BaseModel):
    """Opções avançadas de uma classificação com IA (validadas antes de abrir o stream)."""

    versao_prompt: str | None = None
    temperatura: float = 0.0
    usar_cache: bool = True
    persona: str = "sites_lp"
    usar_prefiltro_regras: bool = True
    usar_short_circuit_saturado: bool = True
    usar_html: bool = True
    usar_pagespeed: bool = False
    usar_dns: bool = True
    usar_saude_links: bool = True
    dispositivo_pagespeed: Literal["mobile", "desktop"] = "mobile"
    categorias_pagespeed: list[str] = ["performance", "seo"]
    chave_pagespeed: str = ""
    tamanho_lote: int = 5


class StatusPedido(BaseModel):
    status: Literal["nao_contatado", "contatado", "respondeu", "descartado"]


class ChavePedido(BaseModel):
    chave: str = ""


def _ler_bytes_csv(arquivo: UploadFile) -> tuple[bytes, str]:
    conteudo = arquivo.file.read(LIMITE_BYTES + 1)
    if len(conteudo) > LIMITE_BYTES:
        raise HTTPException(413, f"O arquivo passa de {LIMITE_BYTES // (1024 * 1024)} MB. Divida o CSV em partes menores.")
    return conteudo, arquivo.filename or "arquivo enviado"


def envio_csv(arquivo: Annotated[UploadFile, File()]) -> tuple[pd.DataFrame, bytes, str]:
    """Valida o arquivo enviado antes de qualquer classificação e guarda os bytes para extrair contatos locais."""
    conteudo, nome = _ler_bytes_csv(arquivo)
    memoria = io.BytesIO(conteudo)
    memoria.name = nome
    try:
        leads = carregar_leads(memoria)
    except (ValueError, pd.errors.ParserError) as erro:
        raise HTTPException(400, str(erro)) from erro
    if leads.empty:
        raise HTTPException(400, "O CSV não tem nenhum lead.")
    return leads, conteudo, nome


def opcoes_llm_do_envio(
    versao_prompt: Annotated[str | None, Form()] = None,
    temperatura: Annotated[float, Form()] = 0.0,
    usar_cache: Annotated[bool, Form()] = True,
    persona: Annotated[str, Form()] = "sites_lp",
    usar_prefiltro_regras: Annotated[bool, Form()] = True,
    usar_short_circuit_saturado: Annotated[bool, Form()] = True,
    usar_html: Annotated[bool, Form()] = True,
    usar_pagespeed: Annotated[bool, Form()] = False,
    usar_dns: Annotated[bool, Form()] = True,
    usar_saude_links: Annotated[bool, Form()] = True,
    dispositivo_pagespeed: Annotated[str, Form()] = "mobile",
    categorias_pagespeed: Annotated[str, Form()] = "performance,seo",
    chave_pagespeed: Annotated[str, Form()] = "",
    tamanho_lote: Annotated[int, Form()] = 5,
) -> OpcoesLlm:
    """Valida todas as opções avançadas antes de abrir o stream JSON Lines."""
    versao = versao_prompt.strip() if versao_prompt else None
    if versao is not None and versao not in llm.PROMPTS_DISPONIVEIS:
        raise HTTPException(400, f"Versão de prompt inválida: {versao}. Opções: {', '.join(llm.PROMPTS_DISPONIVEIS)}.")
    if not (0.0 <= temperatura <= 1.0):
        raise HTTPException(400, "A temperatura precisa ficar entre 0 e 1.")
    persona_limpa = (persona or "sites_lp").strip()
    if persona_limpa not in config.PERSONAS_VALIDAS:
        raise HTTPException(400, f"Persona inválida: {persona_limpa}. Opções: {', '.join(config.PERSONAS_VALIDAS)}.")
    disp = (dispositivo_pagespeed or "mobile").strip().lower()
    if disp not in DISPOSITIVOS_VALIDOS:
        raise HTTPException(400, f"Dispositivo PageSpeed inválido: {disp}. Use mobile ou desktop.")
    cats = [c.strip().lower() for c in (categorias_pagespeed or "").split(",") if c.strip()]
    cats_invalidas = [c for c in cats if c not in CATEGORIAS_VALIDAS]
    if cats_invalidas:
        raise HTTPException(400, f"Categoria PageSpeed inválida: {', '.join(cats_invalidas)}.")
    if not cats:
        cats = ["performance", "seo"]
    if not (1 <= tamanho_lote <= 8):
        raise HTTPException(400, "O tamanho do lote precisa ficar entre 1 e 8.")
    return OpcoesLlm(
        versao_prompt=versao,
        temperatura=temperatura,
        usar_cache=usar_cache,
        persona=persona_limpa,
        usar_prefiltro_regras=usar_prefiltro_regras,
        usar_short_circuit_saturado=usar_short_circuit_saturado,
        usar_html=usar_html,
        usar_pagespeed=usar_pagespeed,
        usar_dns=usar_dns,
        usar_saude_links=usar_saude_links,
        dispositivo_pagespeed=disp,
        categorias_pagespeed=cats,
        chave_pagespeed=chave_pagespeed.strip(),
        tamanho_lote=tamanho_lote,
    )


def _registrar_erro_seguro(erro: Exception) -> None:
    """Registra no terminal apenas metadados seguros do erro da API, nunca chave nem conteúdo de lead."""
    codigo = getattr(erro, "status_code", None)
    corpo = getattr(erro, "body", None)
    erro_cod = None
    erro_param = None
    if isinstance(corpo, dict):
        bloco = corpo.get("error") if isinstance(corpo.get("error"), dict) else corpo
        erro_cod = bloco.get("code") or bloco.get("type")
        erro_param = bloco.get("param")
    log.warning(
        "classificacao erro=%s status=%s code=%s param=%s",
        type(erro).__name__,
        codigo,
        erro_cod,
        erro_param,
    )


def mensagem_de_erro(erro: Exception) -> str:
    """Troca o erro técnico por uma frase que diz o que fazer. Nunca repete o texto bruto da API."""
    if isinstance(erro, RuntimeError):
        return f"{erro} Ou cole a chave no campo da tela, ou use o modo regras."
    codigo = getattr(erro, "status_code", None)
    if codigo == 400:
        return "A API recusou o formato deste pedido (HTTP 400). Os leads já classificados estão no cache. Tente de novo ou troque o prompt em Avançado."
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
        chave_pagespeed_no_env=config.tem_chave_pagespeed(),
        campos_para_llm=llm.CAMPOS_PARA_LLM,
        colunas_enviadas=[coluna for coluna, campo in COLUNAS.items() if campo in llm.CAMPOS_PARA_LLM],
        colunas_sim_ou_nao=list(PRESENCA),
        modos=config.MODOS_ANALISE,
        prompts_disponiveis=list(llm.PROMPTS_DISPONIVEIS),
        personas=[{"id": p["id"], "nome": p["nome"], "resumo": p["resumo"]} for p in config.PERSONAS_VENDEDOR],
        limites_modo=dict(config.LIMITES_MODO),
        tokens_medios_por_lead=dict(config.TOKENS_MEDIOS_POR_LEAD),
    )


@app.post("/api/inspecionar")
def inspecionar(arquivo: Annotated[UploadFile, File()]) -> dict:
    """Resume o CSV (linhas, colunas, avisos e sites) sem iniciar a classificação."""
    conteudo, nome = _ler_bytes_csv(arquivo)
    memoria = io.BytesIO(conteudo)
    memoria.name = nome
    try:
        resumo = inspecionar_csv(memoria)
    except (ValueError, pd.errors.ParserError) as erro:
        raise HTTPException(400, str(erro)) from erro
    return {**resumo, "tamanho_bytes": len(conteudo)}


@app.post("/api/cache/limpar")
def limpar_cache(
    envio: Annotated[tuple[pd.DataFrame, bytes, str], Depends(envio_csv)],
    opcoes: Annotated[OpcoesLlm, Depends(opcoes_llm_do_envio)],
) -> dict:
    """Remove do cache só os leads presentes neste CSV (para o prompt, persona e temperatura informados)."""
    leads, _, _ = envio
    try:
        removidos = llm.limpar_cache_leads(
            leads,
            versao_prompt=opcoes.versao_prompt,
            temperatura=opcoes.temperatura,
            persona=opcoes.persona,
        )
    except TypeError:  # testes que simulam limpar_cache_leads sem persona
        removidos = llm.limpar_cache_leads(leads, versao_prompt=opcoes.versao_prompt, temperatura=opcoes.temperatura)
    return {"removidos": removidos}


@app.get("/api/exemplo")
def exemplo() -> FileResponse:
    """Os 30 leads fictícios, para testar a tela sem um CSV real."""
    return FileResponse(RAIZ / "data" / "leads_ficticios.csv", media_type="text/csv", filename="leads_ficticios.csv")


def motor_do_envio(
    classificador: Annotated[Literal["llm", "regras", "normal", "rapido", "profundo"], Form()] = "llm",
) -> str:
    """Valida o modo escolhido antes de abrir o stream e devolve o motor interno (regras ou llm)."""
    try:
        return config.resolver_classificador(classificador)
    except ValueError as erro:
        raise HTTPException(400, str(erro)) from erro


def validar_limite_do_envio(
    envio: Annotated[tuple[pd.DataFrame, bytes, str], Depends(envio_csv)],
    motor: Annotated[str, Depends(motor_do_envio)],
) -> tuple[pd.DataFrame, bytes, str, str]:
    """Recusa CSV acima do limite do modo Normal (300 leads) antes de iniciar o stream HTTP 200."""
    leads, bytes_csv, nome_arquivo = envio
    limite = config.LIMITES_MODO.get("normal")
    if motor == "llm" and limite is not None and len(leads) > limite:
        raise HTTPException(
            400,
            f"O modo Normal aceita até {limite} leads por arquivo (este CSV tem {len(leads)}). "
            "Divida o CSV em partes menores ou use o modo Rápido (1.000+ leads offline).",
        )
    return leads, bytes_csv, nome_arquivo, motor


@app.post("/classificar")
def classificar(
    validado: Annotated[tuple[pd.DataFrame, bytes, str, str], Depends(validar_limite_do_envio)],
    opcoes: Annotated[OpcoesLlm, Depends(opcoes_llm_do_envio)],
    chave: Annotated[str, Form()] = "",
) -> Iterable[Evento]:
    """Classifica os leads e responde em JSON Lines: uma linha por lead e, no fim, o ranking."""
    leads, bytes_csv, nome_arquivo, motor = validado
    # As chaves da tela valem só para este pedido. Nunca são gravadas, registradas em log nem devolvidas.
    cliente = llm.cliente_com_chave(chave.strip()) if chave.strip() else None
    versao_efetiva = opcoes.versao_prompt or ("v6" if motor == "profundo" else config.VERSAO_PROMPT)
    usar_ia = motor in ("llm", "profundo")

    mem_contatos = io.BytesIO(bytes_csv)
    mem_contatos.name = nome_arquivo
    contatos_locais = extrair_contatos_locais(mem_contatos)
    mem_emails = io.BytesIO(bytes_csv)
    mem_emails.name = nome_arquivo
    emails_brutos = extrair_emails_para_sinal(mem_emails)

    inicio = time.monotonic()
    try:
        for etapa in ranquear_em_etapas(
            leads,
            motor,
            cliente,
            versao_prompt=versao_efetiva if motor == "profundo" else opcoes.versao_prompt,
            temperatura=opcoes.temperatura,
            usar_cache=opcoes.usar_cache,
            contatos_locais=contatos_locais,
            emails_brutos=emails_brutos,
            persona=opcoes.persona,
            usar_prefiltro_regras=opcoes.usar_prefiltro_regras,
            usar_short_circuit_saturado=opcoes.usar_short_circuit_saturado,
            usar_html=opcoes.usar_html,
            usar_pagespeed=opcoes.usar_pagespeed,
            usar_dns=opcoes.usar_dns,
            usar_saude_links=opcoes.usar_saude_links,
            dispositivo_pagespeed=opcoes.dispositivo_pagespeed,
            categorias_pagespeed=opcoes.categorias_pagespeed,
            chave_pagespeed=opcoes.chave_pagespeed,
            tamanho_lote=opcoes.tamanho_lote,
        ):
            if "ranking" in etapa:
                duracao = round(time.monotonic() - inicio, 1)
                ranking = json.loads(etapa["ranking"].to_json(orient="records"))
                hist_id = gravar_no_historico(
                    ranking,
                    nome_arquivo,
                    motor,
                    versao_prompt=versao_efetiva,
                    duracao_segundos=duracao,
                    contatos_locais=contatos_locais,
                    persona=opcoes.persona if usar_ia else None,
                    screenshots_locais=etapa.get("screenshots_locais") or None,
                )
                yield Evento(
                    ranking=ranking,
                    historico_id=hist_id,
                    duracao_segundos=duracao,
                    economizados_regras=etapa.get("economizados_regras"),
                    economizados_saturado=etapa.get("economizados_saturado"),
                    economizados_triagem=etapa.get("economizados_triagem"),
                )
            else:
                yield Evento(**etapa)
    except Exception as erro:
        _registrar_erro_seguro(erro)
        yield Evento(erro=mensagem_de_erro(erro))


def gravar_no_historico(
    ranking: list[dict],
    nome: str | None,
    classificador: str,
    versao_prompt: str | None = None,
    duracao_segundos: float | None = None,
    contatos_locais: dict[str, dict] | None = None,
    persona: str | None = None,
    screenshots_locais: dict[str, str] | None = None,
) -> str | None:
    """Grava a análise. Se o disco falhar, o ranking ainda chega à tela: só o histórico fica sem ela."""
    llm_usada = classificador in ("llm", "profundo")
    try:
        return historico.salvar(
            ranking,
            nome or "arquivo enviado",
            classificador,
            modelo=config.MODELO if llm_usada else None,
            versao_prompt=(versao_prompt or config.VERSAO_PROMPT) if llm_usada else None,
            duracao_segundos=duracao_segundos,
            contatos_locais=contatos_locais,
            persona=persona if llm_usada else None,
            screenshots_locais=screenshots_locais if llm_usada else None,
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


@app.get("/api/historico/{id_analise}/leads/{lead_id}/auditoria")
def auditoria_do_lead(id_analise: str, lead_id: str) -> HTMLResponse:
    """Gera e devolve a Mini-Auditoria HTML de 1 página pronta para salvar como PDF."""
    analise = historico.abrir(id_analise)
    if analise is None:
        raise HTTPException(404, "Análise não encontrada no histórico.")
    lead = next((item for item in analise["ranking"] if item.get("lead_id") == lead_id), None)
    if lead is None:
        raise HTTPException(404, "Lead não encontrado nesta análise.")
    screenshot = (analise.get("screenshots_locais") or {}).get(lead_id)
    return HTMLResponse(
        content=gerar_html_auditoria(lead, analise, screenshot_b64=screenshot),
        headers={"Cache-Control": "no-store"},
    )


@app.patch("/api/historico/{id_analise}/leads/{lead_id}")
def atualizar_status_do_lead(id_analise: str, lead_id: str, pedido: StatusPedido) -> dict:
    """Salva o status comercial de um lead no JSON local da análise."""
    atualizado = historico.atualizar_status_lead(id_analise, lead_id, pedido.status)
    if atualizado is None:
        raise HTTPException(404, "Lead ou análise não encontrada no histórico.")
    return {"lead": atualizado}


@app.post("/api/historico/{id_analise}/leads/{lead_id}/regenerar")
def regenerar_lead(id_analise: str, lead_id: str, pedido: ChavePedido) -> dict:
    """Pede uma nova análise da LLM (sem cache) para um único lead e atualiza o histórico local."""
    analise = historico.abrir(id_analise)
    if analise is None:
        raise HTTPException(404, "Análise não encontrada no histórico.")
    lead = next((item for item in analise["ranking"] if item.get("lead_id") == lead_id), None)
    if lead is None:
        raise HTTPException(404, "Lead não encontrado nesta análise.")

    chave = pedido.chave.strip()
    cliente = llm.cliente_com_chave(chave) if chave else None
    versao = analise.get("versao_prompt") or config.VERSAO_PROMPT
    persona = analise.get("persona") or "sites_lp"
    try:
        veredito = llm.classificar(lead, cliente, versao_prompt=versao, usar_cache=False, persona=persona).model_dump()
    except TypeError:
        veredito = llm.classificar(lead, cliente).model_dump()
    except Exception as erro:
        codigo = 400 if isinstance(erro, RuntimeError) or getattr(erro, "status_code", None) == 401 else 502
        raise HTTPException(codigo, mensagem_de_erro(erro)) from erro

    atualizado = historico.atualizar_veredito_lead(id_analise, lead_id, veredito)
    return {"lead": atualizado}


def _analise_existente(id_analise: str) -> dict:
    analise = historico.abrir(id_analise)
    if analise is None:
        raise HTTPException(404, "Análise não encontrada no histórico.")
    if not analise.get("ranking"):
        raise HTTPException(400, "Esta análise não tem leads para reanalisar.")
    limite = config.LIMITES_MODO.get("normal")
    if limite is not None and len(analise["ranking"]) > limite:
        raise HTTPException(400, f"O modo Normal aceita até {limite} leads por análise.")
    return analise


COLUNAS_BASE_LEAD = [
    "lead_id",
    *COLUNAS.values(),
    *PRESENCA.values(),
    "site_so_rede_social",
    "qtd_canais",
    "faixa_avaliacoes",
    "perfil_presenca",
]


@app.post("/api/historico/{id_analise}/reanalisar-normal")
def reanalisar_no_modo_normal(
    analise: Annotated[dict, Depends(_analise_existente)],
    opcoes: Annotated[OpcoesLlm, Depends(opcoes_llm_do_envio)],
    chave: Annotated[str, Form()] = "",
) -> Iterable[Evento]:
    """Reclassifica no modo Normal (IA) uma análise já salva (ex.: feita antes no modo Rápido)."""
    registros = [{col: lead.get(col) for col in COLUNAS_BASE_LEAD if col in lead} for lead in analise["ranking"]]
    leads = pd.DataFrame(registros)
    cliente = llm.cliente_com_chave(chave.strip()) if chave.strip() else None
    versao_efetiva = opcoes.versao_prompt or config.VERSAO_PROMPT
    inicio = time.monotonic()
    try:
        for etapa in ranquear_em_etapas(
            leads,
            "llm",
            cliente,
            versao_prompt=opcoes.versao_prompt,
            temperatura=opcoes.temperatura,
            usar_cache=opcoes.usar_cache,
            contatos_locais=analise.get("contatos_locais"),
            persona=opcoes.persona,
            usar_prefiltro_regras=opcoes.usar_prefiltro_regras,
            usar_short_circuit_saturado=opcoes.usar_short_circuit_saturado,
            usar_html=opcoes.usar_html,
            usar_pagespeed=opcoes.usar_pagespeed,
            dispositivo_pagespeed=opcoes.dispositivo_pagespeed,
            categorias_pagespeed=opcoes.categorias_pagespeed,
            chave_pagespeed=opcoes.chave_pagespeed,
            tamanho_lote=opcoes.tamanho_lote,
        ):
            if "ranking" in etapa:
                duracao = round(time.monotonic() - inicio, 1)
                ranking = json.loads(etapa["ranking"].to_json(orient="records"))
                hist_id = gravar_no_historico(
                    ranking,
                    analise.get("arquivo"),
                    "llm",
                    versao_prompt=versao_efetiva,
                    duracao_segundos=duracao,
                    contatos_locais=analise.get("contatos_locais"),
                    persona=opcoes.persona,
                    screenshots_locais=etapa.get("screenshots_locais") or None,
                )
                yield Evento(
                    ranking=ranking,
                    historico_id=hist_id,
                    duracao_segundos=duracao,
                    economizados_regras=etapa.get("economizados_regras"),
                    economizados_saturado=etapa.get("economizados_saturado"),
                )
            else:
                yield Evento(**etapa)
    except Exception as erro:
        _registrar_erro_seguro(erro)
        yield Evento(erro=mensagem_de_erro(erro))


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
