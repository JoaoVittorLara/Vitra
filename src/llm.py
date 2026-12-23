"""Classificador LLM: envia um lead à LLM, valida a resposta e guarda no cache."""

import hashlib
import json
import logging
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
PROMPTS_DISPONIVEIS = ("v4", "v3", "v2")  # versões que a tela deixa escolher em Avançado
TextoCurto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Veredito(BaseModel):
    """A resposta para um lead. Um campo a mais, a menos ou fora do formato é erro."""

    model_config = ConfigDict(extra="forbid")

    bom_lead: bool
    prioridade: Literal[1, 2, 3]
    tipo_oferta: TipoOferta
    motivo: TextoCurto
    lacunas: list[TextoCurto] = Field(min_length=1, max_length=4)
    gancho_abordagem: Annotated[str, StringConstraints(strip_whitespace=True)]


# Esquema enviado à API. Fica simples de propósito: as regras finas (texto não vazio) valem na validação local.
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
        dados["nota"] = None  # lead sem nota no Google
    return dados


def ler_prompt(versao: str) -> str:
    return (RAIZ / "prompts" / f"classificar_{versao}.txt").read_text(encoding="utf-8")


def _arquivo_de_cache(dados: dict, prompt: str, pasta_cache: Path, temperatura: float = 0.0) -> Path:
    # A chave junta o lead, o provedor, o modelo e o prompt. Se um deles muda, a resposta antiga não serve.
    # Com temperatura 0 a chave fica igual à de antes, para não invalidar o cache que já existe.
    chave = {"lead": dados, "provedor": config.PROVEDOR, "modelo": config.MODELO, "prompt": prompt}
    if temperatura:
        chave["temperatura"] = round(float(temperatura), 2)
    conteudo = json.dumps(chave, sort_keys=True, ensure_ascii=False, default=str)
    return pasta_cache / f"{hashlib.sha256(conteudo.encode('utf-8')).hexdigest()}.json"


@lru_cache(maxsize=1)
def _cliente_groq() -> Groq:
    """Cria o cliente uma vez e reaproveita a conexão em todos os leads."""
    # max_retries: em erro passageiro (rate limit 429, falha de rede, erro 5xx), o SDK espera e tenta
    # de novo, com espera crescente e o tempo que a API informa. Erro de chave ou de pedido não repete.
    return Groq(api_key=config.chave_da_llm(), max_retries=6, timeout=60)


def cliente_com_chave(chave: str) -> Groq:
    """Cria um cliente com a chave que o usuário digitou na tela. A chave não é gravada em lugar nenhum."""
    return Groq(api_key=chave, max_retries=6, timeout=60)


def veio_do_cache(
    lead, pasta_cache: Path = RAIZ / "cache", versao_prompt: str | None = None, temperatura: float = 0.0
) -> bool:
    """Diz se o veredito deste lead já está no cache, ou seja, se classificar não vai chamar a API."""
    prompt = ler_prompt(versao_prompt or config.VERSAO_PROMPT)
    return _arquivo_de_cache(dados_para_llm(lead), prompt, pasta_cache, temperatura).is_file()


def limpar_cache_leads(
    leads: pd.DataFrame, pasta_cache: Path = RAIZ / "cache", versao_prompt: str | None = None, temperatura: float = 0.0
) -> int:
    """Apaga do cache só as respostas destes leads (para o prompt e a temperatura dados). Devolve quantas apagou."""
    prompt = ler_prompt(versao_prompt or config.VERSAO_PROMPT)
    removidos = 0
    for lead in leads.to_dict("records"):
        arquivo = _arquivo_de_cache(dados_para_llm(lead), prompt, pasta_cache, temperatura)
        if arquivo.is_file():
            arquivo.unlink()
            removidos += 1
    return removidos


def perguntar_a_llm(dados: dict, prompt: str, cliente=None, temperatura: float = 0.0) -> Veredito:
    """Envia os dados de um lead à LLM e devolve a resposta já validada. Não conhece o cache.

    Raises:
        pydantic.ValidationError: a LLM respondeu fora do formato do Veredito.
        groq.APIError: a API falhou mesmo depois das novas tentativas.
    """
    cliente = cliente or _cliente_groq()
    resposta = cliente.chat.completions.create(
        model=config.MODELO,
        temperature=float(temperatura),
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(dados, ensure_ascii=False)},
        ],
        response_format={"type": "json_schema", "json_schema": {"name": "veredito", "strict": True, "schema": ESQUEMA}},
    )
    return Veredito.model_validate_json(resposta.choices[0].message.content)


def classificar(
    lead,
    cliente=None,
    pasta_cache: Path = RAIZ / "cache",
    versao_prompt: str | None = None,
    temperatura: float = 0.0,
    usar_cache: bool = True,
) -> Veredito:
    """Devolve o veredito de um lead. Lê o cache antes de chamar a API (a não ser com usar_cache=False)."""
    dados = dados_para_llm(lead)
    prompt = ler_prompt(versao_prompt or config.VERSAO_PROMPT)
    arquivo = _arquivo_de_cache(dados, prompt, pasta_cache, temperatura)

    if usar_cache and arquivo.is_file():
        try:
            veredito = Veredito.model_validate_json(arquivo.read_text(encoding="utf-8"))
            log.info("cache: lido %s", arquivo.name[:12])
            return veredito
        except ValidationError:
            log.warning("cache: arquivo %s corrompido, a API será chamada de novo", arquivo.name[:12])

    veredito = perguntar_a_llm(dados, prompt, cliente, temperatura)

    # Só uma resposta válida chega aqui e entra no cache (a nova resposta substitui a antiga).
    pasta_cache.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(veredito.model_dump_json(), encoding="utf-8")
    log.info("cache: gravado %s", arquivo.name[:12])
    return veredito


def classificar_leads(leads: pd.DataFrame, cliente=None, pasta_cache: Path = RAIZ / "cache") -> pd.DataFrame:
    """Devolve um veredito por lead, com lead_id, empresa e categoria."""
    vereditos = [classificar(lead, cliente, pasta_cache).model_dump() for lead in leads.to_dict("records")]
    return pd.concat([leads[["lead_id", "empresa", "categoria"]], pd.DataFrame(vereditos, index=leads.index)], axis=1)


if __name__ == "__main__":
    # Fase 4: executa o classificador LLM no conjunto de ajuste e salva em results/.
    # INFO mostra no terminal cada pedido à API, cada nova tentativa e cada uso do cache.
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
