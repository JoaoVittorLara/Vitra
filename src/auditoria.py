"""Gerador de Mini-Auditoria HTML/PDF de 1 página por lead (zero dependências externas, 100% escapado)."""

import html


def _esc(valor) -> str:
    return html.escape("" if valor is None else str(valor), quote=True)


def _nota_br(valor) -> str:
    if valor is None:
        return "—"
    try:
        return f"{float(valor):.1f}".replace(".", ",")
    except (TypeError, ValueError):
        return "—"


def _cor_ps(valor: int | None) -> str:
    if valor is None:
        return "#6b7280"
    if valor >= 85:
        return "#15803d"
    if valor >= 50:
        return "#b45309"
    return "#b91c1c"


def gerar_html_auditoria(lead: dict, analise: dict, screenshot_b64: str | None = None) -> str:
    """Renderiza uma Mini-Auditoria consultiva de 1 página A4 pronta para salvar em PDF pelo navegador.

    Todo conteúdo textual passa por html.escape(). Nunca inclui chaves de API, lead_id,
    contatos privados ou jargões internos de qualificação.
    """
    empresa = _esc(lead.get("empresa") or "Empresa analisada")
    categoria = _esc(lead.get("categoria") or "Negócio local")
    local_partes = [p for p in (lead.get("bairro"), lead.get("cidade")) if p]
    uf = lead.get("uf") or ""
    local = _esc(", ".join(local_partes) + (f"/{uf}" if uf and local_partes else uf))

    nota_txt = _nota_br(lead.get("nota"))
    avaliacoes = int(lead.get("avaliacoes") or 0)
    bench = _esc(lead.get("benchmark_fato") or "")

    tecnico = lead.get("tecnico") or {}
    melhorias = lead.get("melhorias_top3") or lead.get("lacunas") or []
    melhorias = [m for m in melhorias if str(m).strip()][:3]
    resumo_exec = _esc(lead.get("tese_venda") or lead.get("motivo") or "")

    # Cartões PageSpeed (quando disponíveis)
    ps_pares = [
        ("Desempenho", tecnico.get("ps_performance")),
        ("SEO Técnico", tecnico.get("ps_seo")),
        ("Acessibilidade", tecnico.get("ps_accessibility")),
        ("Boas Práticas", tecnico.get("ps_best_practices")),
    ]
    ps_validos = [(rot, int(val)) for rot, val in ps_pares if val is not None]
    if ps_validos:
        cards_ps = "".join(
            f'<div class="ps-card"><span>{_esc(rot)}</span>'
            f'<strong style="color:{_cor_ps(val)}">{val}/100</strong></div>'
            for rot, val in ps_validos
        )
        bloco_ps = f'<section class="sec"><h2>Desempenho Mobile · PageSpeed Insights</h2><div class="ps-grid">{cards_ps}</div></section>'
    else:
        bloco_ps = ""

    # Print mobile real capturado pelo PageSpeed (validado estritamente como data:image/)
    if isinstance(screenshot_b64, str) and screenshot_b64.startswith("data:image/"):
        img_segura = html.escape(screenshot_b64, quote=True)
        bloco_print = (
            '<div class="print-box">'
            '<div class="print-label">Prévia Mobile (Google PageSpeed)</div>'
            f'<img src="{img_segura}" alt="Prévia mobile do site">'
            "</div>"
        )
    else:
        bloco_print = (
            '<div class="print-box vazio">'
            '<div class="print-label">Prévia Mobile</div>'
            "<p>Prévia visual disponível quando o PageSpeed Insights estiver ativado no modo Profundo ou Normal.</p>"
            "</div>"
        )

    # Quadro Raio-X Técnico
    rastreadores = [
        nome
        for nome, ok in (
            ("Meta Pixel", tecnico.get("tem_meta_pixel")),
            ("GTM", tecnico.get("tem_gtm")),
            ("Google Ads", tecnico.get("tem_google_ads")),
            ("GA4", tecnico.get("tem_ga4")),
        )
        if ok
    ]
    conv_mapa = {
        1: "Formulário / estático",
        2: "WhatsApp direto no site",
        3: "Agendamento ou checkout online",
    }
    itens_tec: list[tuple[str, str]] = [
        ("Site próprio", "Sim" if (lead.get("tem_site") and not lead.get("site_so_rede_social")) else "Não possui"),
        ("CMS / Plataforma", tecnico.get("cms") or "Não identificado"),
        ("Certificado SSL", "Ativo" if tecnico.get("ssl_ok") else ("Ausente" if "ssl_ok" in tecnico else "—")),
        ("Rastreamento", ", ".join(rastreadores) if rastreadores else ("Nenhum detectado" if "tem_meta_pixel" in tecnico else "—")),
        ("SEO Local (título/H1)", "Presente" if tecnico.get("seo_local_ok") else ("Ausente" if "seo_local_ok" in tecnico else "—")),
        ("LGPD / Privacidade", "Detectado" if tecnico.get("tem_lgpd") else ("Ausente" if "tem_lgpd" in tecnico else "—")),
        ("Fluxo de conversão", conv_mapa.get(tecnico.get("nivel_conversao"), "—")),
    ]
    if tecnico.get("dns_provedor_ns"):
        itens_tec.append(("DNS / Hospedagem", str(tecnico["dns_provedor_ns"])))
    if "tem_email_corporativo_mx" in tecnico:
        mx_txt = str(tecnico.get("dns_provedor_mx") or "Configurado") if tecnico.get("tem_email_corporativo_mx") else "Sem MX corporativo"
        itens_tec.append(("E-mail corporativo (MX)", mx_txt))
    if tecnico.get("links_quebrados"):
        itens_tec.append(("Links internos", f"{int(tecnico['links_quebrados'])} com erro (404+)"))
    if tecnico.get("lcp_s") is not None:
        itens_tec.append(("LCP (carregamento)", f"{_nota_br(tecnico['lcp_s'])} s"))

    linhas_tec = "".join(
        f'<div class="tec-row"><span>{_esc(k)}</span><strong>{_esc(v)}</strong></div>'
        for k, v in itens_tec
    )

    if melhorias:
        itens_melhorias = "".join(
            f'<li><span class="num">{idx}</span><span>{_esc(texto)}</span></li>'
            for idx, texto in enumerate(melhorias, start=1)
        )
    else:
        itens_melhorias = '<li><span class="num">1</span><span>Revisar presença digital e canais de captação no Google.</span></li>'

    data_analise = _esc((analise.get("data") or "")[:10])

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mini-Auditoria Digital — {empresa}</title>
<style>
  :root {{ --vinho: #73031c; --ink: #111827; --muted: #4b5563; --line: #e5e7eb; --bg: #f8fafc; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: var(--ink); background: var(--bg); line-height: 1.5; }}
  .toolbar {{ position: sticky; top: 0; background: #111; color: #f5dec7; padding: 12px 24px; display: flex; align-items: center; justify-content: space-between; gap: 12px; z-index: 10; }}
  .toolbar strong {{ font-size: 14px; letter-spacing: .02em; }}
  .toolbar button {{ background: var(--vinho); color: #fff; border: 0; border-radius: 8px; padding: 9px 16px; font-size: 13px; font-weight: 600; cursor: pointer; }}
  .toolbar button:hover {{ background: #940b2a; }}
  .folha {{ max-width: 820px; margin: 24px auto; background: #fff; border: 1px solid var(--line); border-radius: 12px; padding: 32px 36px; box-shadow: 0 10px 30px rgba(0,0,0,.06); }}
  .topo {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 20px; padding-bottom: 18px; border-bottom: 2px solid var(--vinho); margin-bottom: 20px; }}
  .topo .tag {{ display: inline-block; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .08em; color: var(--vinho); margin-bottom: 4px; }}
  .topo h1 {{ font-size: 24px; line-height: 1.2; color: var(--ink); }}
  .topo .sub {{ font-size: 13px; color: var(--muted); margin-top: 4px; }}
  .maps-box {{ text-align: right; background: #fdf2f4; border: 1px solid #f5c2cd; border-radius: 10px; padding: 10px 14px; flex: none; }}
  .maps-box strong {{ display: block; font-size: 22px; color: var(--vinho); line-height: 1.1; }}
  .maps-box span {{ display: block; font-size: 11.5px; color: var(--muted); }}
  .bench {{ margin-top: 6px; font-size: 12px; color: var(--vinho); font-weight: 600; }}
  .sec {{ margin-bottom: 18px; }}
  .sec h2 {{ font-size: 12px; text-transform: uppercase; letter-spacing: .08em; color: var(--muted); margin-bottom: 10px; }}
  .resumo {{ font-size: 14px; color: var(--ink); background: #f9fafb; border-left: 3px solid var(--vinho); padding: 12px 14px; border-radius: 0 8px 8px 0; }}
  .ps-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }}
  .ps-card {{ border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; background: #fff; }}
  .ps-card span {{ display: block; font-size: 11px; color: var(--muted); }}
  .ps-card strong {{ display: block; font-size: 18px; margin-top: 2px; }}
  .corpo-2col {{ display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(200px, .85fr); gap: 18px; align-items: start; margin-bottom: 18px; }}
  .tec-grid {{ border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }}
  .tec-row {{ display: flex; justify-content: space-between; gap: 12px; padding: 8px 12px; border-bottom: 1px solid var(--line); font-size: 12.5px; }}
  .tec-row:last-child {{ border-bottom: 0; }}
  .tec-row span {{ color: var(--muted); }}
  .tec-row strong {{ color: var(--ink); text-align: right; }}
  .print-box {{ border: 1px solid var(--line); border-radius: 10px; padding: 10px; background: #fafafa; text-align: center; }}
  .print-label {{ font-size: 11px; font-weight: 600; color: var(--muted); margin-bottom: 8px; }}
  .print-box img {{ width: 100%; max-height: 290px; object-fit: contain; border-radius: 6px; border: 1px solid var(--line); }}
  .print-box.vazio p {{ font-size: 12px; color: var(--muted); padding: 24px 10px; }}
  .top3 {{ list-style: none; display: grid; gap: 8px; }}
  .top3 li {{ display: flex; align-items: flex-start; gap: 10px; border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; font-size: 13.5px; background: #fff; }}
  .top3 .num {{ width: 22px; height: 22px; border-radius: 50%; background: var(--vinho); color: #fff; font-size: 12px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex: none; }}
  .rodape {{ margin-top: 20px; padding-top: 12px; border-top: 1px solid var(--line); display: flex; justify-content: space-between; font-size: 11px; color: var(--muted); }}
  @page {{ size: A4; margin: 12mm; }}
  @media print {{
    body {{ background: #fff; }}
    .toolbar {{ display: none !important; }}
    .folha {{ margin: 0; padding: 0; border: 0; box-shadow: none; max-width: 100%; }}
  }}
</style>
</head>
<body>
  <div class="toolbar">
    <strong>Vitra · Mini-Auditoria Digital ({empresa})</strong>
    <button type="button" onclick="window.print()">Salvar como PDF / Imprimir</button>
  </div>
  <main class="folha">
    <header class="topo">
      <div>
        <span class="tag">Mini-Auditoria de Presença Digital</span>
        <h1>{empresa}</h1>
        <p class="sub">{categoria}{f" · {local}" if local else ""}</p>
        {f'<p class="bench">{bench}</p>' if bench else ""}
      </div>
      <div class="maps-box">
        <strong>★ {nota_txt}</strong>
        <span>{avaliacoes} avaliações no Google</span>
      </div>
    </header>

    {f'<section class="sec"><h2>Diagnóstico Executivo</h2><p class="resumo">{resumo_exec}</p></section>' if resumo_exec else ""}

    {bloco_ps}

    <div class="corpo-2col">
      <section class="sec" style="margin-bottom:0">
        <h2>Raio-X Técnico</h2>
        <div class="tec-grid">{linhas_tec}</div>
      </section>
      {bloco_print}
    </div>

    <section class="sec" style="margin-bottom:0">
      <h2>Top 3 Melhorias Prioritárias</h2>
      <ol class="top3">{itens_melhorias}</ol>
    </section>

    <footer class="rodape">
      <span>Diagnóstico técnico auxiliar gerado com Vitra</span>
      <span>{f"Análise de {data_analise}" if data_analise else ""}</span>
    </footer>
  </main>
</body>
</html>"""
