"""Lê o CSV exportado pelo Prospecta e devolve só os dados que podem ir à LLM."""

import hashlib

import pandas as pd

# Coluna do CSV do Prospecta -> nome usado no projeto.
COLUNAS = {
    "Empresa": "empresa",
    "Categoria": "categoria",
    "Tipo de telefone": "tipo_telefone",
    "Bairro": "bairro",
    "Cidade": "cidade",
    "UF": "uf",
    "Nota": "nota",
    "Avaliações": "avaliacoes",
}

# Colunas de contato que viram sim/não: o projeto sabe que o canal existe, mas não guarda o contato.
PRESENCA = {
    "Site": "tem_site",
    "WhatsApp": "tem_whatsapp",
    "E-mail": "tem_email",
    "Instagram": "tem_instagram",
    "Facebook": "tem_facebook",
    "LinkedIn": "tem_linkedin",
}

# Um "site" com um destes endereços é só um perfil de rede social, não um site próprio.
REDES_SOCIAIS = ("instagram.com", "facebook.com", "linktr.ee", "wa.me", "whatsapp.com")


def faixa_avaliacoes(qtd: int) -> str:
    """Classifica o volume de avaliações no Google Maps em faixas para dar contexto de tração à LLM."""
    if qtd <= 0:
        return "sem_avaliacoes"
    if qtd < 20:
        return "poucas"
    if qtd < 100:
        return "media"
    if qtd < 500:
        return "alta"
    return "muito_alta"


def perfil_presenca(site_proprio: bool, rede_social: bool, tem_whatsapp: bool) -> str:
    """Resume a presença digital do lead sem incluir nenhum dado de contato."""
    if site_proprio:
        return "site_proprio"
    if rede_social:
        return "redes_sem_site"
    if tem_whatsapp:
        return "so_whatsapp"
    return "sem_presenca"


def _ler_csv_bruto(caminho) -> pd.DataFrame:
    """Lê o CSV do Prospecta como texto, confere as colunas obrigatórias e tira os espaços das pontas.

    Raises:
        FileNotFoundError: o arquivo não existe.
        ValueError: o CSV não tem as colunas do Prospecta.
    """
    bruto = pd.read_csv(caminho, sep=";", dtype=str, encoding="utf-8-sig", keep_default_na=False)

    obrigatorias = [*COLUNAS, *PRESENCA, "Endereço"]
    ausentes = [coluna for coluna in obrigatorias if coluna not in bruto.columns]
    if ausentes:
        nome = getattr(caminho, "name", caminho)  # a interface envia o arquivo em memória, com o nome original
        raise ValueError(
            f"O arquivo '{nome}' não parece ser um CSV do Prospecta. "
            f"Colunas ausentes: {', '.join(ausentes)}. "
            "O CSV precisa usar ';' como separador."
        )
    return bruto.apply(lambda coluna: coluna.str.strip())


def _lead_ids(bruto: pd.DataFrame) -> list[str]:
    """O CSV não tem identificador. O endereço entra só no hash e não fica no resultado.

    O "L" na frente impede o Excel de ler o código como número (ex.: "1e45...") e estragá-lo.
    """
    chave = bruto["Empresa"] + "|" + bruto["Endereço"] + "|" + bruto["Cidade"]
    return ["L" + hashlib.sha1(texto.encode("utf-8")).hexdigest()[:10] for texto in chave]


def carregar_leads(caminho) -> pd.DataFrame:
    """Lê o CSV do Prospecta e devolve um lead por linha, sem colunas de contato.

    Linhas sem o nome da empresa são ignoradas.

    Raises:
        FileNotFoundError: o arquivo não existe.
        ValueError: o CSV não tem as colunas do Prospecta.
    """
    bruto = _ler_csv_bruto(caminho)
    bruto = bruto[bruto["Empresa"] != ""].reset_index(drop=True)
    leads = bruto[list(COLUNAS)].rename(columns=COLUNAS)

    # O Prospecta grava a nota com vírgula decimal ("4,7"). Nota vazia vira NaN.
    leads["nota"] = pd.to_numeric(leads["nota"].str.replace(",", "."), errors="coerce")
    leads["avaliacoes"] = pd.to_numeric(leads["avaliacoes"], errors="coerce").fillna(0).astype(int)

    for origem, destino in PRESENCA.items():
        leads[destino] = bruto[origem] != ""
    site = bruto["Site"].str.lower()
    leads["site_so_rede_social"] = site.apply(lambda url: any(rede in url for rede in REDES_SOCIAIS)).astype(bool)

    site_proprio = leads["tem_site"] & ~leads["site_so_rede_social"]
    instagram = leads["tem_instagram"] | leads["site_so_rede_social"]
    rede_social = instagram | leads["tem_facebook"] | leads["tem_linkedin"]
    leads["qtd_canais"] = (
        site_proprio.astype(int)
        + leads["tem_whatsapp"].astype(int)
        + leads["tem_email"].astype(int)
        + instagram.astype(int)
        + leads["tem_facebook"].astype(int)
        + leads["tem_linkedin"].astype(int)
    )
    leads["faixa_avaliacoes"] = leads["avaliacoes"].map(faixa_avaliacoes)
    leads["perfil_presenca"] = [
        perfil_presenca(sp, rs, wa) for sp, rs, wa in zip(site_proprio, rede_social, leads["tem_whatsapp"], strict=True)
    ]

    leads.insert(0, "lead_id", _lead_ids(bruto))

    # A mesma empresa exportada duas vezes conta como um lead só.
    return leads.drop_duplicates("lead_id").reset_index(drop=True)


def _site_proprio(site: pd.Series) -> pd.Series:
    """True onde o campo Site tem um endereço que não é só um perfil de rede social."""
    minusculo = site.str.lower()
    return (site != "") & ~minusculo.apply(lambda url: any(rede in url for rede in REDES_SOCIAIS))


def inspecionar_csv(caminho) -> dict:
    """Resume o CSV antes de classificar: linhas, colunas, avisos nos dados e quantos leads têm site próprio.

    Raises:
        FileNotFoundError: o arquivo não existe.
        ValueError: o CSV não tem as colunas do Prospecta.
    """
    bruto = _ler_csv_bruto(caminho)
    sem_nome = int((bruto["Empresa"] == "").sum())
    nomeado = bruto[bruto["Empresa"] != ""].reset_index(drop=True)
    nomeado = nomeado.assign(lead_id=_lead_ids(nomeado))
    duplicados = int(nomeado.duplicated("lead_id").sum())
    unicos = nomeado.drop_duplicates("lead_id")
    com_site = int(_site_proprio(unicos["Site"]).sum())

    avisos = []
    if sem_nome:
        avisos.append(f"{sem_nome} {'linha sem nome será ignorada' if sem_nome == 1 else 'linhas sem nome serão ignoradas'}")
    if duplicados:
        avisos.append(f"{duplicados} {'lead duplicado' if duplicados == 1 else 'leads duplicados'}: mantemos o primeiro")
    return {
        "total_linhas": int(len(bruto)),
        "colunas": list(bruto.columns),
        "sem_nome": sem_nome,
        "duplicados": duplicados,
        "leads_validos": int(len(unicos)),
        "com_site": com_site,
        "sem_site": int(len(unicos)) - com_site,
        "avisos": avisos,
    }


# Coluna do CSV -> campo guardado só no histórico local. Nada disto vai à LLM.
CONTATOS_LOCAIS = {
    "Telefone": "telefone",
    "WhatsApp": "whatsapp",
    "Link WhatsApp": "link_whatsapp",
    "Google Maps": "google_maps_url",
}


def extrair_contatos_locais(caminho) -> dict[str, dict]:
    """Devolve, por lead_id, os contatos do CSV (telefone, WhatsApp, site e Google Maps).

    Serve só para os botões da tela e para o histórico local (pasta fora do Git).
    O llm.py nunca chama esta função: contato não vai à LLM.
    """
    bruto = _ler_csv_bruto(caminho)
    bruto = bruto[bruto["Empresa"] != ""].reset_index(drop=True)
    bruto = bruto.assign(lead_id=_lead_ids(bruto)).drop_duplicates("lead_id")
    site_proprio = _site_proprio(bruto["Site"])

    contatos = {}
    for indice, linha in bruto.iterrows():
        contato = {campo: linha[coluna] for coluna, campo in CONTATOS_LOCAIS.items() if coluna in bruto.columns and linha[coluna] != ""}
        if site_proprio[indice]:
            contato["site_url"] = linha["Site"]
        if contato:
            contatos[linha["lead_id"]] = contato
    return contatos


def extrair_emails_para_sinal(caminho) -> dict[str, str]:
    """Lê a coluna E-mail apenas em memória para a Camada 1 sinalizar e-mail gratuito (booleano).

    O endereço nunca é salvo no histórico, nunca vai na resposta da API e nunca vai à LLM.
    """
    bruto = _ler_csv_bruto(caminho)
    bruto = bruto[bruto["Empresa"] != ""].reset_index(drop=True)
    bruto = bruto.assign(lead_id=_lead_ids(bruto)).drop_duplicates("lead_id")
    if "E-mail" not in bruto.columns:
        return {}
    return {linha["lead_id"]: linha["E-mail"] for _, linha in bruto.iterrows() if linha["E-mail"] != ""}


def carregar_gabarito(caminho) -> pd.DataFrame:
    """Lê um arquivo de gabarito e devolve lead_id, bom_lead, prioridade e motivo.

    `bom_lead` vira True/False. `prioridade` e `motivo` ficam como o operador escreveu.

    Raises:
        ValueError: falta uma coluna, ou `bom_lead` não é "sim" nem "não".
    """
    colunas = ["lead_id", "bom_lead", "prioridade", "motivo"]
    gabarito = pd.read_csv(caminho, sep=";", dtype=str, encoding="utf-8-sig", keep_default_na=False)

    ausentes = [coluna for coluna in colunas if coluna not in gabarito.columns]
    if ausentes:
        raise ValueError(f"O gabarito '{caminho}' não tem as colunas: {', '.join(ausentes)}.")

    gabarito = gabarito[colunas].apply(lambda coluna: coluna.str.strip())
    gabarito = gabarito[gabarito["lead_id"] != ""]  # o Excel deixa linhas vazias no fim do arquivo

    respostas = gabarito["bom_lead"].str.lower().map({"sim": True, "não": False, "nao": False})
    if respostas.isna().any():
        invalidos = gabarito.loc[respostas.isna(), "lead_id"].tolist()
        raise ValueError(
            f"No gabarito '{caminho}', a coluna bom_lead precisa ser 'sim' ou 'não'. "
            f"Leads com outro valor: {', '.join(invalidos)}."
        )
    gabarito["bom_lead"] = respostas.astype(bool)
    return gabarito.reset_index(drop=True)
