"""Cache técnico local em JSON com TTL (padrão 10 dias) para sinais de HTML e PageSpeed."""

import hashlib
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

log = logging.getLogger(__name__)

PASTA_PADRAO = Path(__file__).parent.parent.parent / "cache" / "tecnico"
TTL_DIAS_PADRAO = 10


def normalizar_url(url: str) -> str:
    """Normaliza esquema, host e barra final para gerar chaves estáveis de cache."""
    limpa = (url or "").strip()
    if not limpa:
        return ""
    if "://" not in limpa:
        limpa = f"https://{limpa}"
    partes = urlparse(limpa)
    esquema = (partes.scheme or "https").lower()
    host = (partes.netloc or "").lower()
    caminho = partes.path.rstrip("/") or ""
    query = f"?{partes.query}" if partes.query else ""
    return f"{esquema}://{host}{caminho}{query}"


def chave_cache(tipo: str, url: str, opcoes: dict | None = None) -> str:
    """Gera hash SHA-256 determinístico para (tipo, url_normalizada, opcoes)."""
    payload = {
        "tipo": tipo,
        "url": normalizar_url(url),
        "opcoes": opcoes or {},
    }
    texto = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _caminho(tipo: str, url: str, opcoes: dict | None, pasta: Path | None) -> Path:
    diretorio = pasta or PASTA_PADRAO
    return diretorio / f"{tipo}_{chave_cache(tipo, url, opcoes)}.json"


def ler_cache(
    tipo: str,
    url: str,
    opcoes: dict | None = None,
    pasta: Path | None = None,
    agora: datetime | None = None,
) -> dict | None:
    """Lê o cache técnico se existir e ainda não tiver expirado. Em erro ou expiração, devolve None."""
    arquivo = _caminho(tipo, url, opcoes, pasta)
    if not arquivo.is_file():
        return None
    try:
        envelope = json.loads(arquivo.read_text(encoding="utf-8"))
        expira_em = datetime.fromisoformat(envelope["expira_em"])
        referencia = agora or datetime.now(timezone.utc)
        if expira_em.tzinfo is None:
            expira_em = expira_em.replace(tzinfo=timezone.utc)
        if referencia >= expira_em:
            return None
        dados = envelope.get("dados")
        return dados if isinstance(dados, dict) else None
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        log.warning("cache técnico corrompido ou ilegível: %s", arquivo.name)
        return None


def gravar_cache(
    tipo: str,
    url: str,
    dados: dict,
    opcoes: dict | None = None,
    ttl_dias: int = TTL_DIAS_PADRAO,
    pasta: Path | None = None,
    agora: datetime | None = None,
) -> Path:
    """Grava resultado técnico no cache local de forma atômica com expiração em UTC."""
    arquivo = _caminho(tipo, url, opcoes, pasta)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    referencia = agora or datetime.now(timezone.utc)
    envelope = {
        "tipo": tipo,
        "criado_em": referencia.isoformat(),
        "expira_em": (referencia + timedelta(days=ttl_dias)).isoformat(),
        "dados": dados,
    }
    temporario = arquivo.with_suffix(".tmp")
    temporario.write_text(json.dumps(envelope, ensure_ascii=False), encoding="utf-8")
    temporario.replace(arquivo)
    return arquivo


def limpar_cache_tecnico(pasta: Path | None = None) -> int:
    """Remove todos os arquivos do cache técnico local e devolve quantos foram apagados."""
    diretorio = pasta or PASTA_PADRAO
    if not diretorio.is_dir():
        return 0
    removidos = 0
    for arquivo in diretorio.glob("*.json"):
        try:
            arquivo.unlink()
            removidos += 1
        except OSError:
            pass
    return removidos
