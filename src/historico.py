"""Histórico das análises feitas pela tela: um arquivo JSON por análise, na pasta historico/.

A pasta fica fora do Git: ela guarda o nome das empresas analisadas. Os contatos não entram
no ranking (ficam separados em contatos_locais). A chave da LLM nunca é gravada aqui.
"""

import json
import re
import secrets
from datetime import datetime
from pathlib import Path

PASTA = Path(__file__).parent.parent / "historico"
STATUS_COMERCIAIS = ("nao_contatado", "contatado", "respondeu", "descartado")
CAMPOS_DO_VEREDITO = (
    "bom_lead",
    "prioridade",
    "tipo_oferta",
    "motivo",
    "lacunas",
    "gancho_abordagem",
    "tese_venda",
    "melhorias_top3",
    "abordagens",
)
# Só um id neste formato vira nome de arquivo. Os microssegundos mantêm a ordem de duas análises no mesmo segundo.
FORMATO_ID = re.compile(r"\d{8}-\d{6}-\d{6}-[0-9a-f]{6}")


def salvar(
    ranking: list[dict],
    arquivo: str,
    classificador: str,
    modelo: str | None = None,
    versao_prompt: str | None = None,
    duracao_segundos: float | None = None,
    contatos_locais: dict[str, dict] | None = None,
    persona: str | None = None,
    screenshots_locais: dict[str, str] | None = None,
) -> str:
    """Grava uma análise e devolve o id. O id nasce aqui: o nome enviado pelo usuário nunca vira caminho."""
    agora = datetime.now()
    id_analise = f"{agora:%Y%m%d-%H%M%S-%f}-{secrets.token_hex(3)}"
    analise = {
        "id": id_analise,
        "data": agora.isoformat(timespec="seconds"),
        "arquivo": arquivo,
        "classificador": classificador,
        "modelo": modelo,
        "versao_prompt": versao_prompt,
        "ranking": ranking,
    }
    if persona:
        analise["persona"] = persona
    if duracao_segundos is not None:
        analise["duracao_segundos"] = round(duracao_segundos, 1)
    if contatos_locais is not None:
        analise["contatos_locais"] = contatos_locais
    if screenshots_locais:
        analise["screenshots_locais"] = screenshots_locais
    PASTA.mkdir(exist_ok=True)
    _gravar(PASTA / f"{id_analise}.json", analise)
    return id_analise


def _gravar(caminho: Path, analise: dict) -> None:
    """Grava num arquivo temporário e troca de nome, para um erro no meio não estragar a análise."""
    temporario = caminho.with_suffix(".tmp")
    temporario.write_text(json.dumps(analise, ensure_ascii=False), encoding="utf-8")
    temporario.replace(caminho)


def _lead_da_analise(id_analise: str, lead_id: str) -> tuple[dict, dict] | None:
    """Devolve (análise, lead) ou None se o id é inválido ou a análise ou o lead não existem."""
    analise = abrir(id_analise)
    if analise is None:
        return None
    lead = next((item for item in analise["ranking"] if item.get("lead_id") == lead_id), None)
    return (analise, lead) if lead is not None else None


def atualizar_status_lead(id_analise: str, lead_id: str, status: str) -> dict | None:
    """Grava o status comercial de um lead. Devolve o lead, ou None se ele não existe."""
    if status not in STATUS_COMERCIAIS:
        raise ValueError(f"Status inválido: {status}")
    achado = _lead_da_analise(id_analise, lead_id)
    if achado is None:
        return None
    analise, lead = achado
    lead["status_comercial"] = status
    _gravar(PASTA / f"{id_analise}.json", analise)
    return lead


def atualizar_veredito_lead(id_analise: str, lead_id: str, novos_campos: dict) -> dict | None:
    """Troca o veredito de um lead (botão Regenerar). Devolve o lead, ou None se ele não existe."""
    achado = _lead_da_analise(id_analise, lead_id)
    if achado is None:
        return None
    analise, lead = achado
    lead.update({campo: novos_campos[campo] for campo in CAMPOS_DO_VEREDITO if campo in novos_campos})
    lead["do_cache"] = False
    _gravar(PASTA / f"{id_analise}.json", analise)
    return lead


def abrir(id_analise: str) -> dict | None:
    """Devolve a análise, ou None se o id não tem o formato certo ou não existe."""
    if not FORMATO_ID.fullmatch(id_analise):
        return None
    caminho = PASTA / f"{id_analise}.json"
    return _ler(caminho) if caminho.is_file() else None


def _ler(caminho: Path) -> dict | None:
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _todas() -> list[dict]:
    """Todas as análises, da mais nova para a mais antiga."""
    caminhos = sorted((c for c in PASTA.glob("*.json") if FORMATO_ID.fullmatch(c.stem)), reverse=True)
    return [analise for analise in map(_ler, caminhos) if analise]


def _media(leads) -> float | None:
    notas = [lead["nota"] for lead in leads if lead.get("nota") is not None]
    return round(sum(notas) / len(notas), 2) if notas else None


def _contar(leads) -> dict:
    """Bons leads e prioridades, contados como na tela: a prioridade só vale para bom lead."""
    bons = [lead for lead in leads if lead.get("bom_lead")]
    return {"bons": len(bons), **{f"p{n}": sum(lead.get("prioridade") == n for lead in bons) for n in (1, 2, 3)}}


def resumo(analise: dict) -> dict:
    leads = analise["ranking"]
    return {
        **{
            campo: analise.get(campo)
            for campo in ("id", "data", "arquivo", "classificador", "modelo", "versao_prompt", "persona", "duracao_segundos")
        },
        "leads": len(leads),
        "nota_media": _media(leads),
        **_contar(leads),
    }


def listar() -> list[dict]:
    return [resumo(analise) for analise in _todas()]


def painel() -> dict:
    """Os números do dashboard, somados sobre todo o histórico."""
    analises = _todas()
    empresas = {}
    for analise in reversed(analises):
        empresas.update((lead["lead_id"], lead) for lead in analise["ranking"])
    unicas = list(empresas.values())
    return {
        "arquivos": len(analises),
        "empresas": len(unicas),
        "com_nota": sum(lead.get("nota") is not None for lead in unicas),
        "nota_media": _media(unicas),
        **_contar(unicas),
        "llm": sum(analise["classificador"] == "llm" for analise in analises),
        "profundo": sum(analise["classificador"] == "profundo" for analise in analises),
        "regras": sum(analise["classificador"] == "regras" for analise in analises),
        "do_cache": sum(bool(lead.get("do_cache")) for analise in analises for lead in analise["ranking"]),
        "ultimas": [resumo(analise) for analise in analises[:5]],
    }
