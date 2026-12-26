"""Camada 1 (100% offline, em memória): benchmarking do CSV, detector de redes e validação de contato sem PII."""

import re
import unicodedata
from collections import Counter
from urllib.parse import urlparse

import pandas as pd

from src import baseline

# Domínios de e-mail gratuito usados para sinalizar falta de e-mail corporativo em empresas com site próprio.
DOMINIOS_EMAIL_GRATUITO = frozenset(
    {
        "gmail.com",
        "googlemail.com",
        "hotmail.com",
        "hotmail.com.br",
        "outlook.com",
        "outlook.com.br",
        "live.com",
        "yahoo.com",
        "yahoo.com.br",
        "icloud.com",
        "uol.com.br",
        "bol.com.br",
        "terra.com.br",
        "ig.com.br",
        "globo.com",
    }
)

# Termos genéricos de nicho e preposições ignorados ao comparar prefixo de nome para detectar franquias/redes.
TERMOS_GENERICOS = frozenset(
    {
        "de", "da", "do", "das", "dos", "e", "em", "na", "no", "com", "para", "ltda", "me", "epp", "sa", "eireli",
        "clinica", "consultorio", "centro", "instituto", "espaco", "studio", "salao", "barbearia", "padaria",
        "panificadora", "confeitaria", "restaurante", "lanchonete", "pizzaria", "hamburgueria", "cafe", "cafeteria",
        "pet", "shop", "petshop", "veterinaria", "banho", "tosa", "academia", "imobiliaria", "imoveis",
        "oficina", "mecanica", "auto", "eletrica", "loja", "casa", "mercado", "supermercado", "farmacia",
        "drogaria", "otica", "escola", "colegio", "hotel", "pousada", "dr", "dra", "odontologia", "odontologica",
        "dentista", "advocacia", "escritorio", "contabilidade", "estetica", "beleza", "saude", "pilates",
    }
)  # fmt: skip

_RE_CELULAR_BR = re.compile(r"^(?:55)?[1-9]{2}9\d{8}$")
_RE_EMAIL = re.compile(r"^[^@\s]+@([a-z0-9.-]+\.[a-z]{2,})$", re.IGNORECASE)


def _normalizar_texto(texto: str) -> str:
    limpo = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", limpo.lower()).strip()


def _digitos(texto: str) -> str:
    return re.sub(r"\D", "", str(texto or ""))


def _extrair_dominio(url: str) -> str:
    limpa = (url or "").strip()
    if not limpa:
        return ""
    if "://" not in limpa:
        limpa = f"https://{limpa}"
    host = (urlparse(limpa).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def _chave_marca(nome: str) -> str:
    """Extrai assinatura da marca (2 primeiras palavras distintivas) para detectar unidades da mesma rede."""
    palavras = [p for p in re.findall(r"[a-z0-9]+", _normalizar_texto(nome)) if len(p) >= 2 and p not in TERMOS_GENERICOS]
    if len(palavras) >= 2:
        return f"{palavras[0]} {palavras[1]}"
    return ""


def validar_whatsapp_br(valor: str) -> tuple[bool, str | None]:
    """Valida celular brasileiro com 9º dígito via Regex e devolve (valido, link_wa_me_local)."""
    digitos = _digitos(valor)
    if not digitos or not _RE_CELULAR_BR.match(digitos):
        return False, None
    com_ddi = digitos if digitos.startswith("55") and len(digitos) == 13 else f"55{digitos[-11:]}"
    return True, f"https://wa.me/{com_ddi}"


def email_eh_gratuito(email: str) -> bool:
    """Retorna True se o e-mail informado pertence a provedor gratuito (ex.: @gmail, @hotmail)."""
    m = _RE_EMAIL.match((email or "").strip())
    if not m:
        return False
    return m.group(1).lower() in DOMINIOS_EMAIL_GRATUITO


def _calcular_benchmarking(leads: pd.DataFrame) -> pd.DataFrame:
    """Agrupa o CSV em memória por Cidade/Bairro + Categoria e compara cada lead à média local."""
    aux = pd.DataFrame(
        {
            "cidade_n": leads["cidade"].map(_normalizar_texto),
            "bairro_n": leads["bairro"].map(_normalizar_texto),
            "cat_n": leads["categoria"].map(_normalizar_texto),
            "nota": pd.to_numeric(leads["nota"], errors="coerce"),
            "avaliacoes": pd.to_numeric(leads["avaliacoes"], errors="coerce").fillna(0),
        },
        index=leads.index,
    )

    grp_bairro = aux.groupby(["cidade_n", "bairro_n", "cat_n"], dropna=False).agg(
        n_nota=("nota", "count"),
        nota_media=("nota", "mean"),
        aval_media=("avaliacoes", "mean"),
    )
    grp_cidade = aux.groupby(["cidade_n", "cat_n"], dropna=False).agg(
        n_nota=("nota", "count"),
        nota_media=("nota", "mean"),
        aval_media=("avaliacoes", "mean"),
    )
    grp_cat = aux.groupby(["cat_n"], dropna=False).agg(
        n_nota=("nota", "count"),
        nota_media=("nota", "mean"),
        aval_media=("avaliacoes", "mean"),
    )

    medias_nota = []
    medias_aval = []
    deltas = []
    escopos = []
    fatos = []

    for idx in leads.index:
        c = aux.at[idx, "cidade_n"]
        b = aux.at[idx, "bairro_n"]
        cat = aux.at[idx, "cat_n"]
        nota_lead = aux.at[idx, "nota"]

        nota_med = None
        aval_med = None
        escopo = ""

        if b and (c, b, cat) in grp_bairro.index and grp_bairro.loc[(c, b, cat), "n_nota"] >= 2:
            row = grp_bairro.loc[(c, b, cat)]
            nota_med = round(float(row["nota_media"]), 2)
            aval_med = int(round(float(row["aval_media"])))
            escopo = "bairro"
        elif c and (c, cat) in grp_cidade.index and grp_cidade.loc[(c, cat), "n_nota"] >= 2:
            row = grp_cidade.loc[(c, cat)]
            nota_med = round(float(row["nota_media"]), 2)
            aval_med = int(round(float(row["aval_media"])))
            escopo = "cidade"
        elif cat and cat in grp_cat.index and grp_cat.loc[cat, "n_nota"] >= 2:
            row = grp_cat.loc[cat]
            nota_med = round(float(row["nota_media"]), 2)
            aval_med = int(round(float(row["aval_media"])))
            escopo = "categoria"

        delta = None
        fato = ""
        if nota_med is not None and pd.notna(nota_lead):
            delta = round(float(nota_lead) - nota_med, 2)
            rotulo_escopo = {"bairro": "bairro", "cidade": "cidade", "categoria": "categoria"}[escopo]
            nota_str = f"{float(nota_lead):.1f}".replace(".", ",")
            med_str = f"{nota_med:.1f}".replace(".", ",")
            if delta >= 0.15:
                fato = f"nota {nota_str} acima da média da {rotulo_escopo} ({med_str})"
            elif delta <= -0.15:
                fato = f"nota {nota_str} abaixo da média da {rotulo_escopo} ({med_str})"
            else:
                fato = f"nota {nota_str} na média da {rotulo_escopo} ({med_str})"

        medias_nota.append(nota_med)
        medias_aval.append(aval_med)
        deltas.append(delta)
        escopos.append(escopo)
        fatos.append(fato)

    return pd.DataFrame(
        {
            "nota_media_local": medias_nota,
            "avaliacoes_media_local": medias_aval,
            "delta_nota_local": deltas,
            "benchmark_escopo": escopos,
            "benchmark_fato": fatos,
        },
        index=leads.index,
    )


def _detectar_redes(leads: pd.DataFrame, contatos_locais: dict[str, dict] | None) -> tuple[list[bool], list[int]]:
    """Detecta redes/franquias por mesmo domínio, mesmo telefone/WhatsApp ou marca repetida no CSV."""
    contatos = contatos_locais or {}
    dominios: list[str] = []
    fones: list[str] = []
    marcas: list[str] = []

    for row in leads.to_dict("records"):
        lid = row["lead_id"]
        c = contatos.get(lid, {})
        dom = _extrair_dominio(c.get("site_url", ""))
        fone = _digitos(c.get("whatsapp") or c.get("telefone") or "")
        if len(fone) < 10:
            fone = ""
        elif fone.startswith("55") and len(fone) in (12, 13):
            fone = fone[2:]
        marca = _chave_marca(row.get("empresa", ""))
        dominios.append(dom)
        fones.append(fone)
        marcas.append(marca)

    conta_dom = Counter(d for d in dominios if d)
    conta_fone = Counter(f for f in fones if f)
    conta_marca = Counter(m for m in marcas if m)

    is_rede_lista = []
    unidades_lista = []
    for dom, fone, marca in zip(dominios, fones, marcas, strict=True):
        unidades = max(
            conta_dom.get(dom, 1) if dom else 1,
            conta_fone.get(fone, 1) if fone else 1,
            conta_marca.get(marca, 1) if marca else 1,
        )
        is_rede_lista.append(unidades >= 2)
        unidades_lista.append(int(unidades))
    return is_rede_lista, unidades_lista


def score_triagem_rapida(lead) -> int:
    """Calcula score determinístico (0..100) baseado nas 5 regras, tração, presença e sinais da Camada 1."""
    regra = baseline.classificar_regras_do_operador(lead)
    bom = bool(regra["bom_lead"])
    nota_val = lead.get("nota")
    tem_nota = nota_val is not None and not pd.isna(nota_val)
    avaliacoes = int(lead.get("avaliacoes") or 0)
    perfil = lead.get("perfil_presenca") or ""
    qtd_canais = int(lead.get("qtd_canais") or 0)

    if not bom:
        score = 10
        if tem_nota and float(nota_val) >= 3.5:
            score += 8
        if avaliacoes >= 20:
            score += 5
        return max(0, min(25, score))

    score = 45
    if tem_nota:
        n = float(nota_val)
        if n >= 4.8:
            score += 20
        elif n >= 4.5:
            score += 15
        elif n >= 4.2:
            score += 10
        elif n >= 4.0:
            score += 5

    if avaliacoes >= 500:
        score += 15
    elif avaliacoes >= 100:
        score += 12
    elif avaliacoes >= 20:
        score += 8
    elif avaliacoes >= 5:
        score += 4

    if perfil == "redes_sem_site":
        score += 15
    elif perfil == "site_proprio":
        score += 12
    elif perfil == "so_whatsapp":
        score += 5

    score += min(5, max(0, qtd_canais))

    delta = lead.get("delta_nota_local")
    if delta is not None and not pd.isna(delta):
        if float(delta) >= 0.2:
            score += 5
        elif float(delta) <= -0.3:
            score -= 5

    if lead.get("is_rede"):
        score -= 15

    if lead.get("email_gratuito_com_site"):
        score += 3

    return max(0, min(100, int(score)))


def enriquecer_camada1(
    leads: pd.DataFrame,
    contatos_locais: dict[str, dict] | None = None,
    emails_brutos: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Aplica toda a Camada 1 offline sobre o DataFrame de leads sem adicionar nenhum dado de contato (PII).

    Adiciona:
    - Benchmarking local: nota_media_local, avaliacoes_media_local, delta_nota_local, benchmark_escopo, benchmark_fato
    - Detector de redes: is_rede, unidades_no_csv
    - Validador de contato (apenas booleanos): whatsapp_valido, email_gratuito_com_site
    - Triagem determinística: score_rapido (0..100)
    """
    if leads.empty:
        return leads.copy()

    resultado = leads.copy()
    bench = _calcular_benchmarking(resultado)
    for col in bench.columns:
        resultado[col] = bench[col]

    is_rede, unidades = _detectar_redes(resultado, contatos_locais)
    resultado["is_rede"] = is_rede
    resultado["unidades_no_csv"] = unidades

    contatos = contatos_locais or {}
    emails = emails_brutos or {}
    wa_validos: list[bool] = []
    email_gratuitos: list[bool] = []

    for row in resultado.to_dict("records"):
        lid = row["lead_id"]
        c = contatos.get(lid, {})
        wa_ok, wa_link = validar_whatsapp_br(c.get("whatsapp") or c.get("link_whatsapp") or "")
        wa_validos.append(wa_ok)
        # Se o contato local tinha número válido mas sem link wa.me, enriquece apenas o dicionário local (fora do DataFrame).
        if wa_ok and wa_link and lid in contatos and not contatos[lid].get("link_whatsapp"):
            contatos[lid]["link_whatsapp"] = wa_link

        site_proprio = bool(row.get("tem_site")) and not bool(row.get("site_so_rede_social"))
        email_gratuitos.append(bool(site_proprio and email_eh_gratuito(emails.get(lid, ""))))

    resultado["whatsapp_valido"] = wa_validos
    resultado["email_gratuito_com_site"] = email_gratuitos
    resultado["score_rapido"] = [score_triagem_rapida(row) for row in resultado.to_dict("records")]
    return resultado


def selecionar_top_triagem(leads_enriq: pd.DataFrame, limite: int = 60) -> set[str]:
    """Seleciona os lead_id dos Top `limite` leads pelo score_rapido (desempate por avaliações)."""
    if leads_enriq.empty or limite <= 0:
        return set()
    ordenado = leads_enriq.sort_values(["score_rapido", "avaliacoes"], ascending=[False, False])
    return set(ordenado.head(int(limite))["lead_id"].tolist())
