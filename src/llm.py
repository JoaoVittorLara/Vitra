"""Classificador LLM: envia leads à LLM (unitário, lote Normal v5 ou Profundo v6), valida e guarda no cache."""

import hashlib
import json
import logging
import time
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

import pandas as pd
from groq import Groq
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from src import config
from src.load import carregar_gabarito, carregar_leads, faixa_avaliacoes, perfil_presenca

log = logging.getLogger(__name__)
RAIZ = Path(__file__).parent.parent

# Só estes campos vão à LLM. Nome da empresa, lead_id e qualquer contato ficam de fora.
CAMPOS_PARA_LLM = [
    "categoria", "bairro", "cidade", "uf", "nota", "avaliacoes", "faixa_avaliacoes", "tipo_telefone",
    "tem_site", "site_so_rede_social", "tem_whatsapp", "tem_email",
    "tem_instagram", "tem_facebook", "tem_linkedin", "qtd_canais", "perfil_presenca",
]  # fmt: skip

TipoOferta = Literal["site_novo", "melhoria_site", "descartar"]
PROMPTS_DISPONIVEIS = ("v6", "v5", "v4", "v3", "v2")  # versões que a tela deixa escolher em Avançado
TextoCurto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ATRASOS_BACKOFF_429 = (15, 30, 60)


class Veredito(BaseModel):
    """A resposta para um lead. Campos opcionais extras existem só no modo Profundo (v6)."""

    model_config = ConfigDict(extra="forbid")

    bom_lead: bool
    prioridade: Literal[1, 2, 3]
    tipo_oferta: TipoOferta
    motivo: TextoCurto
    lacunas: list[TextoCurto] = Field(min_length=1, max_length=4)
    gancho_abordagem: Annotated[str, StringConstraints(strip_whitespace=True)]
    tese_venda: str | None = None
    melhorias_top3: list[TextoCurto] | None = None
    abordagens: dict[str, str] | None = None


class _ItemLoteCurto(BaseModel):
    """Schema curto por item no modo de lote Normal (v5)."""

    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=1)
    bom: bool
    prio: Literal[1, 2, 3]
    oferta: TipoOferta
    motivo: TextoCurto
    lacunas: list[TextoCurto] = Field(min_length=1, max_length=4)
    msg: Annotated[str, StringConstraints(strip_whitespace=True)]

    def para_veredito(self) -> Veredito:
        return Veredito(
            bom_lead=self.bom,
            prioridade=self.prio,
            tipo_oferta=self.oferta,
            motivo=self.motivo,
            lacunas=self.lacunas,
            gancho_abordagem=self.msg,
        )


class _RespostaLote(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resultados: list[_ItemLoteCurto]


class _ItemLoteProfundo(BaseModel):
    """Schema estruturado do Modo Profundo (v6): tese, Top 3 melhorias e 3 variações de abordagem."""

    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=1)
    bom: bool
    prio: Literal[1, 2, 3]
    oferta: TipoOferta
    motivo: TextoCurto
    lacunas: list[TextoCurto] = Field(min_length=1, max_length=4)
    tese: TextoCurto
    top3: list[TextoCurto] = Field(min_length=1, max_length=3)
    ab_curta: Annotated[str, StringConstraints(strip_whitespace=True)]
    ab_consultiva: Annotated[str, StringConstraints(strip_whitespace=True)]
    ab_audio: Annotated[str, StringConstraints(strip_whitespace=True)]

    def para_veredito(self) -> Veredito:
        abordagens = (
            {"curta": self.ab_curta, "consultiva": self.ab_consultiva, "audio_30s": self.ab_audio}
            if (self.ab_curta or self.ab_consultiva or self.ab_audio)
            else None
        )
        return Veredito(
            bom_lead=self.bom,
            prioridade=self.prio,
            tipo_oferta=self.oferta,
            motivo=self.motivo,
            lacunas=self.lacunas,
            gancho_abordagem=self.ab_curta,
            tese_venda=self.tese,
            melhorias_top3=self.top3,
            abordagens=abordagens,
        )


class _RespostaLoteProfundo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resultados: list[_ItemLoteProfundo]


# Esquema unitário (prompts v2, v3 e v4).
ESQUEMA = {
    "type": "object",
    "properties": {
        "bom_lead": {"type": "boolean"},
        "prioridade": {"type": "integer", "enum": [1, 2, 3]},
        "tipo_oferta": {"type": "string", "enum": ["site_novo", "melhoria_site", "descartar"]},
        "motivo": {"type": "string"},
        "lacunas": {"type": "array", "items": {"type": "string"}},
        "gancho_abordagem": {"type": "string"},
    },
    "required": ["bom_lead", "prioridade", "tipo_oferta", "motivo", "lacunas", "gancho_abordagem"],
    "additionalProperties": False,
}

# Esquema em lote com chaves curtas (prompt v5).
ESQUEMA_LOTE = {
    "type": "object",
    "properties": {
        "resultados": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "bom": {"type": "boolean"},
                    "prio": {"type": "integer", "enum": [1, 2, 3]},
                    "oferta": {"type": "string", "enum": ["site_novo", "melhoria_site", "descartar"]},
                    "motivo": {"type": "string"},
                    "lacunas": {"type": "array", "items": {"type": "string"}},
                    "msg": {"type": "string"},
                },
                "required": ["id", "bom", "prio", "oferta", "motivo", "lacunas", "msg"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["resultados"],
    "additionalProperties": False,
}

# Esquema em lote do Modo Profundo (prompt v6).
ESQUEMA_PROFUNDO = {
    "type": "object",
    "properties": {
        "resultados": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "bom": {"type": "boolean"},
                    "prio": {"type": "integer", "enum": [1, 2, 3]},
                    "oferta": {"type": "string", "enum": ["site_novo", "melhoria_site", "descartar"]},
                    "motivo": {"type": "string"},
                    "lacunas": {"type": "array", "items": {"type": "string"}},
                    "tese": {"type": "string"},
                    "top3": {"type": "array", "items": {"type": "string"}},
                    "ab_curta": {"type": "string"},
                    "ab_consultiva": {"type": "string"},
                    "ab_audio": {"type": "string"},
                },
                "required": [
                    "id", "bom", "prio", "oferta", "motivo", "lacunas",
                    "tese", "top3", "ab_curta", "ab_consultiva", "ab_audio",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["resultados"],
    "additionalProperties": False,
}


def dados_para_llm(lead) -> dict:
    """Separa do lead só os campos que a LLM pode receber (sem contato nem nome da empresa)."""
    site_proprio = bool(lead["tem_site"]) and not bool(lead["site_so_rede_social"])
    instagram = bool(lead["tem_instagram"]) or bool(lead["site_so_rede_social"])
    rede_social = instagram or bool(lead["tem_facebook"]) or bool(lead["tem_linkedin"])
    derivados = {
        "qtd_canais": sum(
            map(bool, [site_proprio, lead["tem_whatsapp"], lead["tem_email"], instagram, lead["tem_facebook"], lead["tem_linkedin"]])
        ),
        "faixa_avaliacoes": faixa_avaliacoes(int(lead["avaliacoes"])),
        "perfil_presenca": perfil_presenca(site_proprio, rede_social, bool(lead["tem_whatsapp"])),
    }
    dados = {campo: lead[campo] if campo in lead else derivados[campo] for campo in CAMPOS_PARA_LLM}
    if pd.isna(dados["nota"]):
        dados["nota"] = None
    return dados


def montar_ficha_compacta(lead, idx_lote: int, tecnico: dict | None = None, max_fatos: int = 7) -> str:
    """Converte sinais do lead + Camadas 1, 2 e 3 em ficha plana minimalista, 100% sem PII.

    Nunca inclui nome da empresa, lead_id, telefone, WhatsApp, e-mail, endereço ou URL.
    """
    dados = dados_para_llm(lead)
    nota_val = dados["nota"]
    nota_txt = "sem nota" if nota_val is None else f"{float(nota_val):.1f}".replace(".", ",")
    avaliacoes = int(dados["avaliacoes"] or 0)

    local_partes = [p for p in (str(dados.get("bairro") or "").strip(), str(dados.get("cidade") or "").strip()) if p]
    uf = str(dados.get("uf") or "").strip()
    local = ", ".join(local_partes) + (f"/{uf}" if uf and local_partes else uf)

    canais = []
    if dados["tem_site"] and not dados["site_so_rede_social"]:
        canais.append("Site próprio")
    elif dados["site_so_rede_social"]:
        canais.append("Site=rede social")
    if dados["tem_whatsapp"]:
        canais.append("WA")
    if dados["tem_email"]:
        canais.append("Email")
    if dados["tem_instagram"]:
        canais.append("IG")
    if dados["tem_facebook"]:
        canais.append("FB")
    if dados["tem_linkedin"]:
        canais.append("LI")
    if not canais and dados.get("tipo_telefone"):
        canais.append(f"só {dados['tipo_telefone']}")

    partes = [
        f"#{idx_lote}",
        f"{dados['categoria']} ({local})" if local else str(dados["categoria"]),
        f"Maps: {nota_txt} ({avaliacoes} aval., {dados['faixa_avaliacoes']})",
    ]

    bench_fato = str(lead.get("benchmark_fato") or "").strip() if hasattr(lead, "get") else ""
    if bench_fato:
        partes.append(bench_fato)

    partes.append(f"Canais ({dados['qtd_canais']}): {', '.join(canais) if canais else 'nenhum'}")

    if hasattr(lead, "get") and lead.get("is_rede"):
        unidades = int(lead.get("unidades_no_csv") or 2)
        partes.append(f"Rede/Franquia ({unidades} unid. na lista)")
    if hasattr(lead, "get") and lead.get("email_gratuito_com_site"):
        partes.append("E-mail gratuito c/ site")

    fatos_tec = (tecnico or {}).get("fatos") or []
    if fatos_tec:
        partes.append("Site: " + "; ".join(fatos_tec[:max_fatos]))

    return " | ".join(partes)


def ler_prompt(versao: str) -> str:
    if versao == "v6":
        return (RAIZ / "prompts" / "classificar_v6_profundo.txt").read_text(encoding="utf-8")
    if versao == "v5":
        return (RAIZ / "prompts" / "classificar_v5_lote.txt").read_text(encoding="utf-8")
    return (RAIZ / "prompts" / f"classificar_{versao}.txt").read_text(encoding="utf-8")


def montar_prompt_com_persona(prompt: str, persona: str = "sites_lp") -> str:
    """Injeta a instrução da persona do vendedor no prompt quando há o marcador {bloco_persona}."""
    if "{bloco_persona}" in prompt:
        return prompt.replace("{bloco_persona}", config.instrucao_persona(persona))
    return prompt


def _extras_cache(persona: str = "sites_lp", fatos_tecnicos: list[str] | None = None, camada1_sinais: dict | None = None) -> dict | None:
    extras: dict = {}
    if persona and persona != "sites_lp":
        extras["persona"] = persona
    if fatos_tecnicos:
        extras["fatos_tecnicos"] = list(fatos_tecnicos)
    if camada1_sinais:
        limpo = {k: v for k, v in camada1_sinais.items() if v}
        if limpo:
            extras["camada1"] = limpo
    return extras or None


def _sinais_camada1_para_cache(lead) -> dict | None:
    if not hasattr(lead, "get"):
        return None
    sinais = {}
    if lead.get("benchmark_fato"):
        sinais["bench"] = str(lead["benchmark_fato"])
    if lead.get("is_rede"):
        sinais["rede"] = True
    if lead.get("email_gratuito_com_site"):
        sinais["email_gratuito"] = True
    return sinais or None


def _arquivo_de_cache(
    dados: dict,
    prompt: str,
    pasta_cache: Path,
    temperatura: float = 0.0,
    extras: dict | None = None,
) -> Path:
    chave = {"lead": dados, "provedor": config.PROVEDOR, "modelo": config.MODELO, "prompt": prompt}
    if temperatura:
        chave["temperatura"] = round(float(temperatura), 2)
    if extras:
        chave["extras"] = extras
    conteudo = json.dumps(chave, sort_keys=True, ensure_ascii=False, default=str)
    return pasta_cache / f"{hashlib.sha256(conteudo.encode('utf-8')).hexdigest()}.json"


@lru_cache(maxsize=1)
def _cliente_groq() -> Groq:
    """Cria o cliente uma vez e reaproveita a conexão em todos os leads."""
    return Groq(api_key=config.chave_da_llm(), max_retries=6, timeout=60)


def cliente_com_chave(chave: str) -> Groq:
    """Cria um cliente com a chave que o usuário digitou na tela. A chave não é gravada em lugar nenhum."""
    return Groq(api_key=chave, max_retries=6, timeout=60)


def veio_do_cache(
    lead,
    pasta_cache: Path = RAIZ / "cache",
    versao_prompt: str | None = None,
    temperatura: float = 0.0,
    persona: str = "sites_lp",
    fatos_tecnicos: list[str] | None = None,
) -> bool:
    """Diz se o veredito deste lead já está no cache, ou seja, se classificar não vai chamar a API."""
    versao = versao_prompt or config.VERSAO_PROMPT
    prompt = montar_prompt_com_persona(ler_prompt(versao), persona)
    sinais_c1 = _sinais_camada1_para_cache(lead) if versao in ("v5", "v6") else None
    extras = _extras_cache(persona, fatos_tecnicos, sinais_c1)
    return _arquivo_de_cache(dados_para_llm(lead), prompt, pasta_cache, temperatura, extras=extras).is_file()


def limpar_cache_leads(
    leads: pd.DataFrame,
    pasta_cache: Path = RAIZ / "cache",
    versao_prompt: str | None = None,
    temperatura: float = 0.0,
    persona: str = "sites_lp",
) -> int:
    """Apaga do cache só as respostas destes leads (para o prompt, persona e temperatura dados). Devolve quantas apagou."""
    versao = versao_prompt or config.VERSAO_PROMPT
    prompt = montar_prompt_com_persona(ler_prompt(versao), persona)
    removidos = 0
    for lead in leads.to_dict("records"):
        sinais_c1 = _sinais_camada1_para_cache(lead) if versao in ("v5", "v6") else None
        extras = _extras_cache(persona, None, sinais_c1)
        arquivo = _arquivo_de_cache(dados_para_llm(lead), prompt, pasta_cache, temperatura, extras=extras)
        if arquivo.is_file():
            arquivo.unlink()
            removidos += 1
    return removidos


def _chamar_com_backoff(fn, atrasos: tuple[float, ...] = ATRASOS_BACKOFF_429, sleep_fn=time.sleep):
    """Aplica Exponential Backoff em HTTP 429; se falhar todas e houver MODELO_FALLBACK, tenta o fallback."""
    ultima_exc = None
    for tentativa, espera in enumerate((0.0, *atrasos)):
        if espera > 0:
            log.warning("HTTP 429 recebido; aguardando %.0fs (tentativa %d)", espera, tentativa + 1)
            sleep_fn(espera)
        try:
            return fn(config.MODELO)
        except Exception as erro:
            ultima_exc = erro
            if getattr(erro, "status_code", None) != 429:
                raise
    if config.MODELO_FALLBACK and config.MODELO_FALLBACK != config.MODELO:
        log.warning("Tentando modelo fallback configurado: %s", config.MODELO_FALLBACK)
        return fn(config.MODELO_FALLBACK)
    raise ultima_exc


def perguntar_a_llm(dados: dict, prompt: str, cliente=None, temperatura: float = 0.0) -> Veredito:
    """Envia os dados de um lead à LLM e devolve a resposta já validada. Não conhece o cache."""
    cliente = cliente or _cliente_groq()

    def _executar(modelo_nome: str):
        return cliente.chat.completions.create(
            model=modelo_nome,
            temperature=float(temperatura),
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(dados, ensure_ascii=False)},
            ],
            response_format={"type": "json_schema", "json_schema": {"name": "veredito", "strict": True, "schema": ESQUEMA}},
        )

    resposta = _chamar_com_backoff(_executar)
    return Veredito.model_validate_json(resposta.choices[0].message.content)


def perguntar_lote_a_llm(
    fichas: list[str],
    prompt: str,
    cliente=None,
    temperatura: float = 0.0,
    profundo: bool = False,
    atrasos_backoff: tuple[float, ...] = ATRASOS_BACKOFF_429,
    sleep_fn=time.sleep,
) -> dict[int, Veredito]:
    """Envia um lote de fichas compactas em 1 chamada (Normal v5 ou Profundo v6) e devolve {id: Veredito}."""
    cliente = cliente or _cliente_groq()
    conteudo_usuario = "\n".join(fichas)
    # Modelos de raciocínio (gpt-oss-120b) compartilham max_completion_tokens entre pensamento interno e JSON final.
    if profundo:
        max_completion_tokens = min(8192, max(3072, 1400 * len(fichas)))
        esquema = ESQUEMA_PROFUNDO
        nome_esquema = "lote_profundo"
        modelo_resposta = _RespostaLoteProfundo
    else:
        max_completion_tokens = min(8192, max(2048, 900 * len(fichas)))
        esquema = ESQUEMA_LOTE
        nome_esquema = "lote_vereditos"
        modelo_resposta = _RespostaLote

    def _chamar(estrito: bool, usar_reasoning_effort: bool):
        def _executar(modelo_nome: str):
            kwargs = {
                "model": modelo_nome,
                "temperature": float(temperatura),
                "max_completion_tokens": max_completion_tokens,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": conteudo_usuario},
                ],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": nome_esquema, "strict": estrito, "schema": esquema},
                },
            }
            if usar_reasoning_effort and "gpt-oss" in modelo_nome.lower():
                kwargs["reasoning_effort"] = "low"
            return cliente.chat.completions.create(**kwargs)

        return _chamar_com_backoff(_executar, atrasos=atrasos_backoff, sleep_fn=sleep_fn)

    try:
        resposta = _chamar(estrito=True, usar_reasoning_effort=True)
    except Exception as erro:
        if getattr(erro, "status_code", None) != 400:
            raise
        log.warning("lote HTTP 400 com strict=True; tentando novamente com strict=False")
        resposta = _chamar(estrito=False, usar_reasoning_effort=False)

    lote = modelo_resposta.model_validate_json(resposta.choices[0].message.content)
    return {item.id: item.para_veredito() for item in lote.resultados}


def classificar(
    lead,
    cliente=None,
    pasta_cache: Path = RAIZ / "cache",
    versao_prompt: str | None = None,
    temperatura: float = 0.0,
    usar_cache: bool = True,
    persona: str = "sites_lp",
    tecnico: dict | None = None,
) -> Veredito:
    """Devolve o veredito de um lead. Lê o cache antes de chamar a API (a não ser com usar_cache=False)."""
    versao = versao_prompt or config.VERSAO_PROMPT
    if versao in ("v5", "v6"):
        resultados = classificar_lote(
            [(lead, tecnico)],
            cliente=cliente,
            pasta_cache=pasta_cache,
            versao_prompt=versao,
            temperatura=temperatura,
            usar_cache=usar_cache,
            persona=persona,
            tamanho_lote=1,
            pausa_entre_lotes=0.0,
        )
        return resultados[0][0]

    dados = dados_para_llm(lead)
    prompt = montar_prompt_com_persona(ler_prompt(versao), persona)
    fatos = (tecnico or {}).get("fatos") or None
    extras = _extras_cache(persona, fatos)
    arquivo = _arquivo_de_cache(dados, prompt, pasta_cache, temperatura, extras=extras)

    if usar_cache and arquivo.is_file():
        try:
            veredito = Veredito.model_validate_json(arquivo.read_text(encoding="utf-8"))
            log.info("cache: lido %s", arquivo.name[:12])
            return veredito
        except ValidationError:
            log.warning("cache: arquivo %s corrompido, a API será chamada de novo", arquivo.name[:12])

    veredito = perguntar_a_llm(dados, prompt, cliente, temperatura)

    pasta_cache.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(veredito.model_dump_json(), encoding="utf-8")
    log.info("cache: gravado %s", arquivo.name[:12])
    return veredito


def classificar_lote(
    itens: list,
    cliente=None,
    pasta_cache: Path = RAIZ / "cache",
    versao_prompt: str = "v5",
    temperatura: float = 0.0,
    usar_cache: bool = True,
    persona: str = "sites_lp",
    tamanho_lote: int = 5,
    pausa_entre_lotes: float = 2.0,
    atrasos_backoff: tuple[float, ...] = ATRASOS_BACKOFF_429,
    sleep_fn=time.sleep,
) -> list[tuple[Veredito, bool]]:
    """Classifica vários leads usando cache individual por lead + chamadas em lote (v5 Normal ou v6 Profundo)."""
    profundo = versao_prompt == "v6"
    prompt = montar_prompt_com_persona(ler_prompt(versao_prompt), persona)
    teto_lote = 5 if profundo else 8
    tam = max(1, min(teto_lote, int(tamanho_lote)))
    max_fatos = 12 if profundo else 7

    normalizados: list[tuple[dict, dict | None]] = [
        item if isinstance(item, tuple) and len(item) == 2 else (item, None) for item in itens
    ]
    saida: list[tuple[Veredito, bool] | None] = [None] * len(normalizados)
    pendentes: list[tuple[int, dict, dict | None, Path]] = []

    for pos, (lead, tecnico) in enumerate(normalizados):
        dados = dados_para_llm(lead)
        fatos = (tecnico or {}).get("fatos") or None
        extras = _extras_cache(persona, fatos, _sinais_camada1_para_cache(lead))
        arquivo = _arquivo_de_cache(dados, prompt, pasta_cache, temperatura, extras=extras)

        if usar_cache and arquivo.is_file():
            try:
                veredito = Veredito.model_validate_json(arquivo.read_text(encoding="utf-8"))
                saida[pos] = (veredito, True)
                continue
            except ValidationError:
                log.warning("cache: arquivo %s corrompido, será reclassificado", arquivo.name[:12])
        pendentes.append((pos, lead, tecnico, arquivo))

    chamadas_feitas = 0
    for inicio in range(0, len(pendentes), tam):
        bloco = pendentes[inicio : inicio + tam]
        if chamadas_feitas > 0 and pausa_entre_lotes > 0:
            sleep_fn(pausa_entre_lotes)

        fichas = [
            montar_ficha_compacta(lead, idx_lote=i + 1, tecnico=tec, max_fatos=max_fatos)
            for i, (_, lead, tec, _) in enumerate(bloco)
        ]
        chamadas_feitas += 1
        try:
            mapa = perguntar_lote_a_llm(
                fichas,
                prompt,
                cliente=cliente,
                temperatura=temperatura,
                profundo=profundo,
                atrasos_backoff=atrasos_backoff,
                sleep_fn=sleep_fn,
            )
        except Exception as erro:
            if isinstance(erro, ValidationError) or getattr(erro, "status_code", None) == 400:
                log.warning("lote falhou (%s); degradando para fallback unitário", type(erro).__name__)
                mapa = {}
            else:
                raise

        for i, (pos, lead, tec, arquivo) in enumerate(bloco):
            idx_lote = i + 1
            veredito = mapa.get(idx_lote)
            if veredito is None:
                ficha_unit = montar_ficha_compacta(lead, idx_lote=1, tecnico=tec, max_fatos=max_fatos)
                try:
                    unit_res = perguntar_lote_a_llm(
                        [ficha_unit],
                        prompt,
                        cliente=cliente,
                        temperatura=temperatura,
                        profundo=profundo,
                        atrasos_backoff=atrasos_backoff,
                        sleep_fn=sleep_fn,
                    )
                    veredito = unit_res.get(1)
                except Exception as erro_unit:
                    if isinstance(erro_unit, ValidationError) or getattr(erro_unit, "status_code", None) == 400:
                        veredito = None
                    else:
                        raise
                if veredito is None:
                    log.warning("fallback unitário indisponível; usando v4 para este lead")
                    veredito = perguntar_a_llm(dados_para_llm(lead), ler_prompt("v4"), cliente=cliente, temperatura=temperatura)
            pasta_cache.mkdir(parents=True, exist_ok=True)
            arquivo.write_text(veredito.model_dump_json(), encoding="utf-8")
            saida[pos] = (veredito, False)

    return [item for item in saida if item is not None]


def classificar_leads(leads: pd.DataFrame, cliente=None, pasta_cache: Path = RAIZ / "cache") -> pd.DataFrame:
    """Devolve um veredito por lead, com lead_id, empresa e categoria."""
    vereditos = [classificar(lead, cliente, pasta_cache).model_dump() for lead in leads.to_dict("records")]
    return pd.concat([leads[["lead_id", "empresa", "categoria"]], pd.DataFrame(vereditos, index=leads.index)], axis=1)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    leads = carregar_leads(RAIZ / "data" / "leads_ficticios.csv")
    do_ajuste = leads["lead_id"].isin(carregar_gabarito(RAIZ / "data" / "gabarito_ajuste.csv")["lead_id"])
    pasta = RAIZ / "cache"
    antes = len(list(pasta.glob("*.json")))
    vereditos = classificar_leads(leads[do_ajuste])
    chamadas = len(list(pasta.glob("*.json"))) - antes

    (RAIZ / "results").mkdir(exist_ok=True)
    vereditos.assign(bom_lead=vereditos["bom_lead"].map({True: "sim", False: "não"})).to_csv(
        RAIZ / "results" / f"llm_ajuste_{config.VERSAO_PROMPT}.csv", sep=";", index=False, encoding="utf-8-sig"
    )
    print(f"{len(vereditos)} vereditos | chamadas à API: {chamadas} | lidos do cache: {len(vereditos) - chamadas}")
