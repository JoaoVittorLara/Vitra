// Vitra — interface web redesenhada (JavaScript puro, sem framework e sem build).
// Segurança: todo texto vindo do CSV ou do histórico entra com textContent, nunca como HTML.

const $ = (seletor) => document.querySelector(seletor);
const SVG_NS = "http://www.w3.org/2000/svg";
const ICONES_URL = "assets/icones.svg?v=1.0.0";

const PERSONAS_PADRAO = [
  { id: "sites_lp", nome: "Sites e Landing Pages", resumo: "Criação ou modernização de sites e páginas de conversão." },
  { id: "whatsapp_automacao", nome: "Automação de WhatsApp", resumo: "Chatbots, atendimento rápido e fluxos no WhatsApp." },
  { id: "trafego_seo", nome: "Tráfego Pago e SEO Local", resumo: "Anúncios (Meta/Google Ads), Pixel e SEO no Google." },
  { id: "sistemas", nome: "Sistemas e Agendamento", resumo: "Agendamento online, reservas e sistemas sob medida." },
];

const MODOS_PADRAO = [
  {
    id: "rapido",
    classificador: "regras",
    nome: "Rápido",
    selo: "Offline · grátis",
    resumo: "Regras + benchmarking local e detector de redes em memória. Sem chave e sem custo.",
    disponivel: true,
    exige_chave: false,
    limite_leads: null,
  },
  {
    id: "normal",
    classificador: "llm",
    nome: "Normal",
    selo: "IA + Web",
    resumo: "Raio-X HTML, PageSpeed opcional, pré-filtro de economia e IA em lotes (até 300 leads).",
    disponivel: true,
    exige_chave: true,
    limite_leads: 300,
  },
  {
    id: "profundo",
    classificador: "profundo",
    nome: "Profundo",
    selo: "Top 60 · Dossiê",
    resumo: "Top 60 leads com DNS MX/NS, PageSpeed + print mobile, 3 abordagens (incl. áudio 30s) e Mini-Auditoria.",
    disponivel: true,
    exige_chave: true,
    limite_leads: 60,
  },
];

const filtrosPadrao = () => ({ prioridade: "todos", site: null, nota: null, status: null, contatos: [] });
const copiarFiltros = (f) => ({ ...f, contatos: [...f.contatos] });
const contarFiltrosAtivos = (f) =>
  (f.prioridade !== "todos" ? 1 : 0) + (f.site ? 1 : 0) + (f.nota ? 1 : 0) + (f.status ? 1 : 0) + f.contatos.length;
const filtroDataPadrao = () => ({ inicio: null, fim: null, preset: "todos" });
const copiarFiltroData = (f) => ({ inicio: f.inicio, fim: f.fim, preset: f.preset });

const estado = {
  info: null,
  modo: "normal", // "normal" | "rapido"
  etapaWizard: 1, // 1 | 2 | 3 | 4
  avancadoAberto: false,
  opcoes: {
    versao_prompt: "v5",
    temperatura: 0,
    usar_cache: true,
    persona: "sites_lp",
    usar_prefiltro_regras: true,
    usar_short_circuit_saturado: true,
    usar_html: true,
    usar_pagespeed: false,
    usar_dns: true,
    usar_saude_links: true,
    dispositivo_pagespeed: "mobile",
    categorias_pagespeed: ["performance", "seo"],
    tamanho_lote: 5,
  },
  arquivo: null,
  nomeArquivo: "",
  inspecao: null,
  // Classificação em andamento / concluída
  ocupado: false,
  pausado: false,
  reanaliseId: null, // quando rodando reanalisar-normal a partir de uma análise salva
  abortador: null,
  inicioClassificacao: 0,
  tempoAcumuladoMs: 0,
  feitos: 0,
  totalClassificando: 0,
  doCache: 0,
  economizadosRegras: 0,
  economizadosSaturado: 0,
  economizadosTriagem: 0,
  faseAtual: "",
  ultimoEvento: 0,
  ultimosLive: [],
  parcial: { p1: 0, p2: 0, p3: 0, desc: 0 },
  ultimaConcluida: null, // { ranking, historico_id, duracao_segundos, arquivo, classificador, versao_prompt, modelo, data }
  // Ranking aberto em #/analisados/<id>
  analiseId: null,
  analiseAtual: null,
  ranking: null,
  contatosLocais: {},
  filtrados: [],
  buscaRank: "",
  ordemAval: "padrao", // "padrao" | "desc" | "asc"
  modoDoRanking: null,
  metaDoRanking: null,
  doHistorico: null,
  filtros: filtrosPadrao(),
  rascunhoFiltros: filtrosPadrao(),
  filtrosAberto: false,
  selId: null,
  abTab: "curta", // "curta" | "consultiva" | "audio_30s"
  detFechado: false,
  detSecoes: { tecnico: true, lacunas: false, comparacao: false, dados: false },
  // Histórico e dashboard
  painel: null,
  historico: [],
  buscaHist: "",
  filtroModoHist: "todos", // "todos" | "llm" | "regras"
  filtroData: filtroDataPadrao(),
  rascunhoData: filtroDataPadrao(),
  filtroDataAberto: false,
  tela: null,
};

// ---------- utilitários ----------

function el(tag, atributos = {}, ...filhos) {
  const no = document.createElement(tag);
  for (const [nome, valor] of Object.entries(atributos)) {
    if (valor == null || valor === false) continue;
    if (nome === "text") no.textContent = valor;
    else if (nome === "class") no.className = valor;
    else if (valor === true) no.setAttribute(nome, "");
    else no.setAttribute(nome, String(valor));
  }
  no.append(...filhos.filter((filho) => filho != null && filho !== false));
  return no;
}

function iconeSvg(id, classe = "ic") {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("class", classe);
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(SVG_NS, "use");
  use.setAttribute("href", `${ICONES_URL}#${id}`);
  svg.append(use);
  return svg;
}

const numero = (n) => Number(n ?? 0).toLocaleString("pt-BR");
const plural = (n, um, varios) => `${numero(n)} ${n === 1 ? um : varios}`;
const nota = (n) => (n == null ? "—" : Number(n).toFixed(1).replace(".", ","));
const simNao = (valor) => (valor ? "sim" : "não");
const porcento = (parte, todo) => (todo ? Math.round((100 * parte) / todo) : 0);
const diverge = (lead) => lead.bom_lead !== lead.bom_lead_regras;
const dataCurta = (iso) => (iso ? new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "");
const formatarBytes = (bytes) => (bytes >= 1024 * 1024 ? `${(bytes / (1024 * 1024)).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`);
const formatarDuracao = (seg) => {
  if (seg == null) return "instantes";
  const s = Math.max(0, Math.round(seg));
  if (s < 60) return `${s} s`;
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  if (h > 0) return m ? `${h} h ${m} min` : `${h} h`;
  return r ? `${m} min ${r} s` : `${m} min`;
};
const formatarCronometro = (ms) => {
  const totalSeg = Math.max(0, Math.floor((ms || 0) / 1000));
  const h = Math.floor(totalSeg / 3600);
  const m = Math.floor((totalSeg % 3600) / 60);
  const s = totalSeg % 60;
  const pad = (v) => String(v).padStart(2, "0");
  return h > 0 ? `${pad(h)}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
};
const formatarMediaPorLead = (duracaoSeg, totalLeads) => {
  if (duracaoSeg == null || !totalLeads) return null;
  const media = Number(duracaoSeg) / Number(totalLeads);
  if (!Number.isFinite(media) || media < 0) return null;
  if (media < 0.1) return "< 0,1 s/lead";
  if (media < 60) return `${media.toFixed(1).replace(".", ",")} s/lead`;
  return `${formatarDuracao(Math.round(media))}/lead`;
};
const tempoDecorridoMs = () =>
  estado.tempoAcumuladoMs + (estado.ocupado && !estado.pausado && estado.inicioClassificacao ? Date.now() - estado.inicioClassificacao : 0);
const ORIGENS_SEM_IA = new Set(["regras", "regras_prefiltro", "triagem_fora_top60", "short_circuit_saturado"]);
const contarUsoIaRanking = (leads, usaIa) => {
  if (!usaIa) return { enviados: 0, cache: 0, economizados: 0 };
  const cache = leads.filter((l) => l.do_cache).length;
  const economizados = leads.filter((l) => ORIGENS_SEM_IA.has(l.origem_veredito)).length;
  const enviados = Math.max(0, leads.length - cache - economizados);
  return { enviados, cache, economizados };
};
const urlSegura = (url) => {
  if (!url || typeof url !== "string") return null;
  const limpa = url.trim();
  if (/^https?:\/\//i.test(limpa)) return limpa;
  if (/^[a-z0-9.-]+\.[a-z]{2,}(\/|$)/i.test(limpa)) return `https://${limpa}`;
  return null;
};
const rotuloUrl = (url) => url.replace(/^https?:\/\/(www\.)?/i, "").replace(/\/$/, "");
const modosDisponiveis = () => (Array.isArray(estado.info?.modos) && estado.info.modos.length ? estado.info.modos : MODOS_PADRAO);
const personasDisponiveis = () => (Array.isArray(estado.info?.personas) && estado.info.personas.length ? estado.info.personas : PERSONAS_PADRAO);
const nomeDaPersona = (id) => personasDisponiveis().find((p) => p.id === id)?.nome || "Sites e Landing Pages";
const classificadorDoModo = (modo = estado.modo) => (modo === "rapido" ? "regras" : modo === "profundo" ? "profundo" : "llm");
const modoUsaIa = (modo = estado.modo) => modo === "normal" || modo === "profundo";
const rankingUsaIa = (cl = estado.modoDoRanking) => cl === "llm" || cl === "profundo";
const nomeDoModo = (modo = estado.modo) => modosDisponiveis().find((m) => m.id === modo)?.nome || (modo === "rapido" ? "Rápido" : modo === "profundo" ? "Profundo" : "Normal");
const chaveDigitada = () => ($("#chave")?.value || $("#chave-nova")?.value || "").trim();
const chavePagespeedDigitada = () => ($("#adv-ps-chave")?.value || "").trim();

function formatarTokensExtenso(tokens) {
  if (tokens >= 1000) {
    const mil = tokens / 1000;
    const txt = mil >= 10 ? String(Math.round(mil)) : mil.toFixed(1).replace(".", ",");
    return `~${txt} mil tokens`;
  }
  return `~${numero(tokens)} tokens`;
}

function estimarCota(leadsTotal, modo = estado.modo) {
  if (modo === "rapido" || !leadsTotal) {
    return { reqs: 0, tokens: 0, texto: "Nenhuma chamada", sub: "100% offline, sem chave", alerta: null, bloqueado: false };
  }
  const ehProfundo = modo === "profundo";
  const limiteNormal = estado.info?.limites_modo?.normal ?? 300;
  const limiteProfundo = estado.info?.limites_modo?.profundo ?? 60;
  const bloqueado = !ehProfundo && limiteNormal != null && leadsTotal > limiteNormal;
  const op = estado.opcoes;
  const fatorPre = op.usar_prefiltro_regras ? 0.78 : 1.0;
  let leadsParaIa = Math.max(1, Math.round(leadsTotal * fatorPre));
  if (ehProfundo) leadsParaIa = Math.min(leadsParaIa, limiteProfundo);
  const versao = ehProfundo ? "v6" : op.versao_prompt === "v6" ? "v5" : op.versao_prompt;
  const lote = ehProfundo ? Math.min(3, Math.max(1, op.tamanho_lote || 3)) : versao === "v5" ? Math.max(1, op.tamanho_lote || 5) : 1;
  const reqs = Math.ceil(leadsParaIa / lote);
  const tokensPorLead = estado.info?.tokens_medios_por_lead?.[versao] || (ehProfundo ? 520 : versao === "v5" ? 310 : 780);
  const tokens = leadsParaIa * tokensPorLead;
  const limiteDia = estado.info?.pedidos_por_dia || 1000;
  const pctDia = Math.max(1, Math.round((100 * reqs) / limiteDia));
  const texto = `~${plural(reqs, "chamada à IA", "chamadas à IA")}`;
  const sub = `${formatarTokensExtenso(tokens)} · ${pctDia}% do limite/dia`;
  let alerta = null;
  if (bloqueado) {
    alerta = `Este CSV tem ${numero(leadsTotal)} leads e passa do limite de ${numero(limiteNormal)} leads do modo Normal. Divida o arquivo ou selecione o modo Rápido (1.000+ leads offline).`;
  } else if (ehProfundo && leadsTotal > limiteProfundo) {
    alerta = `Triagem automática Top ${limiteProfundo}: o Vitra vai ordenar os ${numero(leadsTotal)} leads pelo score da Camada 1 e rodar o dossiê Profundo nos ${limiteProfundo} melhores (os demais ficam no ranking sem gastar IA).`;
  } else if (reqs > limiteDia * 0.8) {
    alerta = `Estimativa próxima ao limite diário gratuito (${numero(limiteDia)} pedidos/dia). Mantenha o pré-filtro e os lotes ativados.`;
  } else if ((ehProfundo || op.usar_pagespeed) && (estado.inspecao?.com_site || 0) > 40) {
    alerta = `PageSpeed Insights está ativado para ${numero(estado.inspecao.com_site)} sites: cada site leva alguns segundos na primeira consulta (depois fica em cache por 10 dias).`;
  }
  return { reqs, tokens, texto, sub, alerta, bloqueado };
}

function sincronizarInputsChave(valor, origem) {
  for (const id of ["#chave", "#chave-nova"]) {
    const campo = $(id);
    if (campo && campo !== origem && campo.value !== valor) campo.value = valor;
  }
}

function anunciar(texto) {
  const s = $("#status");
  if (s) s.textContent = texto;
}

function avisoIaDispensado() {
  try {
    return sessionStorage.getItem("vitra-aviso-ia-fechado") === "1";
  } catch {
    return false;
  }
}

function dispensarAvisoIa() {
  try {
    sessionStorage.setItem("vitra-aviso-ia-fechado", "1");
  } catch {}
  const avisoDash = $("#aviso-dash");
  if (avisoDash) avisoDash.hidden = true;
  anunciar("Aviso fechado nesta sessão.");
}

function guardar(chave, valor) {
  try {
    localStorage.setItem(chave, valor);
  } catch {}
}

function lembrado(chave) {
  try {
    return localStorage.getItem(chave);
  } catch {
    return null;
  }
}

function esquecer(chave) {
  try {
    localStorage.removeItem(chave);
  } catch {}
}

async function buscarJson(caminho, opcoes) {
  const resposta = await fetch(caminho, opcoes);
  if (!resposta.ok) {
    const detalhe = (await resposta.json().catch(() => null))?.detail;
    throw new Error(typeof detalhe === "string" ? detalhe : `erro ${resposta.status}`);
  }
  return resposta.json();
}

const movimentoReduzido = window.matchMedia("(prefers-reduced-motion: reduce)");

function estimativaTempoDetalhada(linhas, modo = estado.modo) {
  if (modo === "rapido") return { card: "~2 s (instantâneo)", resumo: "~2 s", sub: "100% offline" };
  if (!linhas) return { card: "—", resumo: "—", sub: "" };

  const ehProfundo = modo === "profundo";
  const op = estado.opcoes;
  const fatorPre = op.usar_prefiltro_regras ? 0.78 : 1.0;
  const alvo = ehProfundo ? Math.min(linhas, 60) : linhas;
  const leadsIa = Math.max(1, Math.round(alvo * fatorPre));
  // Cada modo calcula com seu próprio prompt/lote para o card Normal nunca ficar maior que o Profundo.
  const versaoModo = ehProfundo ? "v6" : estado.modo === "normal" && op.versao_prompt !== "v6" ? op.versao_prompt : "v5";
  const lote = ehProfundo ? 3 : versaoModo === "v5" ? 5 : 1;
  const reqs = Math.ceil(leadsIa / lote);
  const tpm = estado.info?.tokens_por_minuto || 8000;
  const tokLead = estado.info?.tokens_medios_por_lead?.[versaoModo] || (ehProfundo ? 520 : versaoModo === "v5" ? 310 : 780);
  // Considera tempo real de rede + pausas obrigatórias pelo limite de tokens/minuto do Groq gratuito.
  const segIaMin = Math.max(reqs * 4.5, ((leadsIa * tokLead) / tpm) * 60);
  const sitesBase = Math.min(leadsIa, estado.inspecao?.com_site ?? Math.round(leadsIa * 0.4));
  const segHtml = op.usar_html ? sitesBase * 1.5 : 0;
  const usaPs = ehProfundo ? (estado.modo === "profundo" ? op.usar_pagespeed : true) : estado.modo === "normal" ? op.usar_pagespeed : false;
  const segPs = usaPs ? sitesBase * 7.5 : 0;
  const segCamada3 = ehProfundo ? sitesBase * 2.5 : 0;

  const minSeg = Math.max(30, segIaMin + segHtml + segPs + segCamada3);
  const maxSeg = minSeg * 1.65;
  const minMin = Math.max(1, Math.round(minSeg / 60));
  const maxMin = Math.max(minMin + 1, Math.round(maxSeg / 60));
  const segPorLead = Math.max(2, Math.round(((minSeg + maxSeg) / 2) / Math.max(1, alvo)));

  const faixa = minMin >= 15 ? "15 min+" : `~${minMin}–${maxMin} min`;
  const ritmo = `~${segPorLead} s/lead`;
  return {
    card: `${faixa} (${ritmo})`,
    resumo: faixa,
    sub: `${ritmo} · varia com pausas da API`,
  };
}

function estimativaCurta(linhas, modo = estado.modo) {
  return estimativaTempoDetalhada(linhas, modo).card;
}

const STATUS_META = {
  nao_contatado: { texto: "Não contatado", classe: "" },
  contatado: { texto: "Contatado", classe: "st-contatado" },
  respondeu: { texto: "Respondeu", classe: "st-respondeu" },
  descartado: { texto: "Descartado", classe: "st-descartado" },
};

const OFERTA_META = {
  site_novo: "Site novo",
  melhoria_site: "Melhoria de site",
  descartar: "Descartar",
};

// ---------- roteamento e telas ----------

const TELAS = ["dashboard", "nova", "analisados", "ranking", "dicas", "config"];
const TITULOS = { dashboard: "#h-dashboard", nova: "#h-nova", analisados: "#h-analisados", ranking: "#titulo", dicas: "#h-dicas", config: "#h-config" };

function rotaDoEndereco() {
  const hash = location.hash.replace(/^#\/?/, "");
  if (!hash) return { tela: "dashboard", id: null };
  const partes = hash.split("/");
  if (partes[0] === "analisados" && partes[1]) return { tela: "ranking", id: decodeURIComponent(partes[1]) };
  if (TELAS.includes(partes[0])) return { tela: partes[0], id: null };
  return { tela: "dashboard", id: null };
}

function irPara(destino) {
  const alvo = `#/${destino.replace(/^#?\/?/, "")}`;
  if (location.hash === alvo) aplicarRota();
  else location.hash = alvo;
}

function mostrarTela(nome) {
  if (!TELAS.includes(nome)) nome = "dashboard";
  const primeira = estado.tela === null;
  if (nome !== "ranking" && estado.filtrosAberto) fecharFiltros(false);
  if (nome !== "analisados" && estado.filtroDataAberto) fecharFiltroData(false);
  estado.tela = nome;

  document.querySelectorAll(".tela").forEach((tela) => {
    const visivel = tela.dataset.tela === nome;
    tela.hidden = !visivel;
    tela.classList.toggle("entra", visivel && !primeira && !movimentoReduzido.matches);
  });

  const navAlvo = nome === "ranking" ? "analisados" : nome;
  document.querySelectorAll(".nav-btn").forEach((item) => {
    if (item.dataset.tela === navAlvo) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  });

  $("#conteudo").scrollTop = 0;
  if (!primeira) $(TITULOS[nome])?.focus({ preventScroll: true });
}

async function aplicarRota() {
  const { tela, id } = rotaDoEndereco();
  if (tela === "ranking" && id) {
    mostrarTela("ranking");
    if (id === "local" && estado.ultimaConcluida) {
      carregarAnaliseNaTelaRanking(estado.ultimaConcluida);
    } else if (estado.analiseId !== id || !estado.ranking) {
      await abrirAnalisePorId(id, false);
    } else {
      desenharRanking();
    }
    return;
  }
  mostrarTela(tela);
  if (tela === "dashboard") await desenharPainel();
  if (tela === "analisados") await desenharHistorico();
  if (tela === "nova") {
    desenharWizard();
    carregarUltimaAnaliseNoAtalho();
  }
  if (tela === "config") desenharConfig();
}

$("#conteudo")?.addEventListener("animationend", (evento) => {
  if (evento.animationName === "tela-in") evento.target.classList.remove("entra");
});
window.addEventListener("hashchange", aplicarRota);
window.addEventListener("resize", () => {
  if (estado.filtrosAberto) posicionarPainelFiltros();
  if (estado.tela === "ranking" && estado.ranking) renderizarJanelaTabela(false);
});

// ---------- modais ----------

function abrirModal(id) {
  const backdrop = $(`#${id}`);
  if (!backdrop) return;
  backdrop.hidden = false;
  backdrop.querySelector(".btn-icon")?.focus();
}

function fecharModal(id) {
  const backdrop = $(`#${id}`);
  if (backdrop) backdrop.hidden = true;
}

document.addEventListener("click", (evento) => {
  const fechar = evento.target.closest("[data-fechar-modal]");
  if (fechar) return fecharModal(fechar.dataset.fecharModal);
  if (evento.target.classList?.contains("modal-backdrop")) return (evento.target.hidden = true);
});

// ---------- banner "Mesmo arquivo analisado N vezes" + Modal Comparar ----------

function encontrarParComparavel(lista) {
  const porArquivo = new Map();
  for (const item of lista || []) {
    const arr = porArquivo.get(item.arquivo) || [];
    arr.push(item);
    porArquivo.set(item.arquivo, arr);
  }
  for (const [arquivo, itens] of porArquivo.entries()) {
    if (itens.length >= 2) {
      return { arquivo, maisNova: itens[0], anterior: itens[1], total: itens.length };
    }
  }
  return null;
}

function rotuloVersaoAnalise(item) {
  if (item.classificador === "llm") return item.versao_prompt ? `prompt ${item.versao_prompt}` : "IA";
  return "Rápido";
}

function desenharBannerComparar(alvo, lista) {
  if (!alvo) return;
  const par = encontrarParComparavel(lista);
  alvo.hidden = !par;
  if (!par) return;
  const rA = rotuloVersaoAnalise(par.anterior);
  const rB = rotuloVersaoAnalise(par.maisNova);
  const btnTexto = rA !== rB ? `Comparar ${rA.replace("prompt ", "")} × ${rB.replace("prompt ", "")}` : "Comparar análises";
  const btn = el("button", { type: "button", class: "btn btn-sec btn-sm", text: btnTexto });
  btn.addEventListener("click", () => abrirComparacao(par.anterior.id, par.maisNova.id));
  alvo.replaceChildren(
    el(
      "div",
      { class: "banner-cmp-esq" },
      iconeSvg("i-git-compare"),
      el(
        "div",
        {},
        el("b", { text: `Mesmo arquivo analisado ${par.total} vezes` }),
        el("small", { text: `${par.arquivo} · ${rA} e ${rB}. Compare quais leads mudaram de prioridade.` }),
      ),
    ),
    btn,
  );
}

async function abrirComparacao(idAntigo, idNovo) {
  $("#modal-cmp-sub").textContent = "Carregando análises…";
  $("#modal-cmp-corpo").replaceChildren(el("p", { class: "nota", text: "Carregando…" }));
  abrirModal("modal-comparar");
  try {
    const [a, b] = await Promise.all([buscarJson(`/api/historico/${encodeURIComponent(idAntigo)}`), buscarJson(`/api/historico/${encodeURIComponent(idNovo)}`)]);
    const mapaA = new Map(a.ranking.map((l) => [l.lead_id, l]));
    const mudancas = [];
    for (const lb of b.ranking) {
      const la = mapaA.get(lb.lead_id);
      if (!la) continue;
      if (la.bom_lead !== lb.bom_lead || la.prioridade !== lb.prioridade) {
        mudancas.push({ empresa: lb.empresa, categoria: lb.categoria, antes: la, depois: lb });
      }
    }
    $("#modal-cmp-sub").textContent = `${b.arquivo} · ${rotuloVersaoAnalise(a)} (${dataCurta(a.data)}) → ${rotuloVersaoAnalise(b)} (${dataCurta(b.data)})`;
    if (!mudancas.length) {
      $("#modal-cmp-corpo").replaceChildren(el("p", { class: "nota", text: "Nenhum lead mudou de veredito ou prioridade entre as duas análises." }));
      return;
    }
    const seloResumo = (l) => (l.bom_lead ? el("span", { class: `prio p${l.prioridade}`, text: `P${l.prioridade}` }) : el("span", { class: "badge b-nao", text: "Descartar" }));
    $("#modal-cmp-corpo").replaceChildren(
      el("p", { class: "nota", text: `${plural(mudancas.length, "lead mudou", "leads mudaram")} entre as duas execuções.` }),
      ...mudancas.map((m) =>
        el(
          "div",
          { class: "cmp-mudanca" },
          el("div", {}, el("b", { text: m.empresa }), el("small", { text: m.categoria })),
          el("div", { class: "cmp-seta" }, seloResumo(m.antes), iconeSvg("i-arrow-right"), seloResumo(m.depois)),
        ),
      ),
    );
  } catch (erro) {
    $("#modal-cmp-corpo").replaceChildren(el("div", { class: "aviso atencao", text: `Não consegui comparar: ${erro.message}` }));
  }
}

// ---------- tabelas compartilhadas de histórico (Dashboard + Analisados) ----------

const COLUNAS_HISTORICO = [["Data"], ["Arquivo"], ["Modo"], ["Leads", "r"], ["Bons leads", "r"], ["Nota média", "r"], [""]];
document.querySelectorAll(".cab-hist").forEach((tr) =>
  tr.replaceChildren(...COLUNAS_HISTORICO.map(([rotulo, cl]) => el("th", { scope: "col", class: cl || "", text: rotulo }))),
);

function badgeModoHistorico(item) {
  if (item.classificador === "profundo") {
    return el("span", { class: "badge b-profundo" }, iconeSvg("i-sparkles"), "IA · Profundo");
  }
  if (item.classificador === "llm") {
    return el("span", { class: "badge b-llm" }, iconeSvg("i-sparkles"), "IA · Normal");
  }
  return el("span", { class: "badge b-rapido" }, iconeSvg("i-zap"), "Regras · Rápido");
}

function desenharLinhasHistorico(corpo, resumos) {
  corpo.replaceChildren(
    ...resumos.map((item) => {
      const pct = porcento(item.bons, item.leads);
      const sub =
        item.classificador === "llm" || item.classificador === "profundo"
          ? `prompt ${item.versao_prompt || (item.classificador === "profundo" ? "v6" : "v4")}${item.modelo ? ` · ${item.modelo}` : ""}`
          : "regras em código";
      return el(
        "tr",
        { "data-id": item.id },
        el("td", { class: "num", text: dataCurta(item.data) }),
        el("td", { class: "nm" }, el("button", { type: "button", title: item.arquivo, text: item.arquivo }), el("small", { text: sub })),
        el("td", {}, badgeModoHistorico(item)),
        el("td", { class: "num r", text: numero(item.leads) }),
        el(
          "td",
          { class: "r" },
          el("span", { class: "bons-cell" }, el("b", { text: numero(item.bons) }), el("em", { text: `${pct}%` }), el("span", { class: "mini-bar" }, el("span", { style: `width:${pct}%` }))),
        ),
        el("td", { class: "num r", text: nota(item.nota_media) }),
        el("td", { class: "r" }, iconeSvg("i-chevron-right", "ic row-seta")),
      );
    }),
  );
}

// ---------- 1. Dashboard ----------

async function desenharPainel() {
  let painel;
  let lista = [];
  try {
    [painel, lista] = await Promise.all([buscarJson("/api/painel"), buscarJson("/api/historico")]);
    estado.painel = painel;
    estado.historico = lista;
  } catch {
    $("#dash-sub").textContent = "Não consegui ler o histórico. Confira se o servidor está aberto.";
    return;
  }

  const vazio = painel.arquivos === 0;
  $("#dash-vazio").hidden = !vazio;
  $("#dash-dados").hidden = vazio;
  const avisoDash = $("#aviso-dash");
  if (avisoDash) avisoDash.hidden = avisoIaDispensado();
  $("#dash-sub").textContent = vazio
    ? "Ainda não há análises no histórico."
    : `${plural(painel.arquivos, "análise", "análises")} · última em ${dataCurta(painel.ultimas[0].data)}`;
  if (vazio) return;

  const pctBons = porcento(painel.bons, painel.empresas);
  const qtdProfundo = painel.profundo || 0;
  const baseArq = qtdProfundo
    ? `${numero(painel.llm)} Normal · ${numero(qtdProfundo)} Profundo · ${numero(painel.regras)} Rápido`
    : `${numero(painel.llm)} no Normal · ${numero(painel.regras)} no Rápido`;
  $("#kpis").replaceChildren(
    el("div", { class: "kpi" }, el("span", { class: "k", text: "Arquivos analisados" }), el("div", { class: "v", text: numero(painel.arquivos) }), el("span", { class: "base", text: baseArq })),
    el("div", { class: "kpi" }, el("span", { class: "k", text: "Empresas analisadas" }), el("div", { class: "v", text: numero(painel.empresas) }), el("span", { class: "base", text: "cada empresa conta uma vez" })),
    el("div", { class: "kpi" }, el("span", { class: "k", text: "Nota média" }), el("div", { class: "v", text: nota(painel.nota_media) }), el("span", { class: "base", text: `de ${plural(painel.com_nota, "empresa com nota", "empresas com nota")}` })),
    el(
      "div",
      { class: "kpi" },
      el("span", { class: "k", text: "Bons leads" }),
      el("div", { class: "v", text: `${pctBons}%` }),
      el("div", { class: "kpi-barra" }, el("span", { style: `width:${pctBons}%` })),
      el("span", { class: "base", text: `${plural(painel.bons, "empresa", "empresas")} valem o contato` }),
    ),
  );

  const barra = (rotulo, n, total, classe) =>
    el(
      "div",
      { class: "barra" },
      el("span", { class: "barra-k", text: rotulo }),
      el("span", { class: "barra-trilho" }, el("span", { class: `barra-v bar-${classe}`, style: `--parte: ${porcento(n, total)}%` })),
      el("span", { class: "barra-n", text: `${numero(n)} · ${porcento(n, total)}%` }),
    );

  $("#dist").replaceChildren(
    barra("Prioridade 1", painel.p1, painel.empresas, "p1"),
    barra("Prioridade 2", painel.p2, painel.empresas, "p2"),
    barra("Prioridade 3", painel.p3, painel.empresas, "p3"),
    barra("Descartar", Math.max(0, painel.empresas - painel.bons), painel.empresas, "nao"),
  );
  $("#modos").replaceChildren(
    barra("Profundo", painel.profundo || 0, painel.arquivos, "profundo"),
    barra("Normal", painel.llm, painel.arquivos, "llm"),
    barra("Rápido", painel.regras, painel.arquivos, "regras"),
    el("p", { class: "nota", text: `Profundo gera dossiê Top 60 com DNS, PageSpeed, 3 abordagens e Mini-Auditoria. Normal usa IA em lotes com Raio-X HTML. Rápido roda offline. ${plural(painel.do_cache, "lead veio", "leads vieram")} do cache.` }),
  );
  desenharLinhasHistorico($("#ultimas"), painel.ultimas);
  desenharBannerComparar($("#dash-comparar"), lista);
}

// ---------- 2. Analisados · Lista + Filtro de datas Flatpickr ----------

const MESES_PT = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];
let fpHistorico = null;
let timerFecharData = null;

function chaveDataLocal(data) {
  const d = data instanceof Date ? data : new Date(data);
  if (Number.isNaN(d.getTime())) return null;
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function dataDeChave(chave) {
  if (!chave) return null;
  const [ano, mes, dia] = chave.split("-").map(Number);
  return new Date(ano, mes - 1, dia);
}

function formatarDataBr(chave) {
  if (!chave) return "";
  const [ano, mes, dia] = chave.split("-");
  return `${dia}/${mes}/${ano}`;
}

function ultimoDiaDoMes(ano, mesIndex) {
  return new Date(ano, mesIndex + 1, 0);
}

function rotuloDoPeriodo(f, curto = false) {
  if (!f?.inicio) return curto ? "Filtrar por data" : "Todo o período";
  const fim = f.fim || f.inicio;
  if (f.inicio === fim) return curto ? formatarDataBr(f.inicio) : `${formatarDataBr(f.inicio)} (1 dia)`;
  const [a1, m1, d1] = f.inicio.split("-").map(Number);
  const [a2, m2, d2] = fim.split("-").map(Number);
  if (a1 === a2 && m1 === 1 && d1 === 1 && m2 === 12 && d2 === 31) return `Ano ${a1}`;
  if (a1 === a2 && m1 === m2 && d1 === 1 && d2 === ultimoDiaDoMes(a1, m1 - 1).getDate()) return `${MESES_PT[m1 - 1]}/${a1}`;
  return `${formatarDataBr(f.inicio)} – ${formatarDataBr(fim)}`;
}

function intervaloDoPreset(preset) {
  if (preset === "todos") return filtroDataPadrao();
  const hoje = new Date();
  hoje.setHours(0, 0, 0, 0);
  let inicio = new Date(hoje);
  let fim = new Date(hoje);
  if (preset === "7d") inicio.setDate(hoje.getDate() - 6);
  else if (preset === "30d") inicio.setDate(hoje.getDate() - 29);
  else if (preset === "mes_atual") {
    inicio = new Date(hoje.getFullYear(), hoje.getMonth(), 1);
    fim = ultimoDiaDoMes(hoje.getFullYear(), hoje.getMonth());
  } else if (preset === "mes_anterior") {
    inicio = new Date(hoje.getFullYear(), hoje.getMonth() - 1, 1);
    fim = ultimoDiaDoMes(hoje.getFullYear(), hoje.getMonth() - 1);
  } else if (preset === "ano_atual") {
    inicio = new Date(hoje.getFullYear(), 0, 1);
    fim = new Date(hoje.getFullYear(), 11, 31);
  }
  return { inicio: chaveDataLocal(inicio), fim: chaveDataLocal(fim), preset };
}

function historicoFiltrado() {
  const q = estado.buscaHist.trim().toLowerCase();
  const { inicio, fim } = estado.filtroData;
  const fimEfetivo = fim || inicio;
  return (estado.historico || []).filter((item) => {
    if (estado.filtroModoHist !== "todos" && item.classificador !== estado.filtroModoHist) return false;
    if (q && !`${item.arquivo} ${item.versao_prompt || ""}`.toLowerCase().includes(q)) return false;
    if (inicio) {
      const chave = chaveDataLocal(item.data);
      if (!chave || chave < inicio || chave > fimEfetivo) return false;
    }
    return true;
  });
}

function sincronizarCalendarioComRascunho() {
  if (!fpHistorico) return;
  const { inicio, fim } = estado.rascunhoData;
  if (!inicio) return fpHistorico.clear(false);
  const d1 = dataDeChave(inicio);
  const d2 = dataDeChave(fim || inicio);
  fpHistorico.setDate(inicio === (fim || inicio) ? [d1] : [d1, d2], false);
  fpHistorico.jumpToDate(d1, false);
}

function garantirCalendarioHistorico() {
  if (fpHistorico || typeof window.flatpickr !== "function") return;
  const input = $("#hist-calendario-input");
  const host = $("#hist-calendario-host");
  if (!input || !host) return;
  fpHistorico = window.flatpickr(input, {
    mode: "range",
    inline: true,
    locale: window.flatpickr.l10ns?.pt || "default",
    appendTo: host,
    dateFormat: "Y-m-d",
    onChange(datas) {
      if (!datas.length) estado.rascunhoData = filtroDataPadrao();
      else {
        const d1 = chaveDataLocal(datas[0]);
        const d2 = datas.length > 1 ? chaveDataLocal(datas[1]) : d1;
        estado.rascunhoData = { inicio: d1 <= d2 ? d1 : d2, fim: d1 <= d2 ? d2 : d1, preset: null };
      }
      desenharUiFiltroData();
    },
  });
}

function desenharUiFiltroData() {
  const ativo = Boolean(estado.filtroData.inicio);
  const botao = $("#btn-filtrar-data");
  const badge = $("#hist-filtro-badge");
  const rotulo = $("#hist-btn-rotulo");
  if (botao) {
    botao.setAttribute("aria-expanded", String(estado.filtroDataAberto));
    botao.classList.toggle("aberto", estado.filtroDataAberto);
    botao.classList.toggle("com-filtros", ativo);
  }
  if (badge) badge.hidden = !ativo;
  if (rotulo) rotulo.textContent = rotuloDoPeriodo(estado.filtroData, true);
  const resumo = $("#hist-data-resumo");
  if (resumo) resumo.textContent = rotuloDoPeriodo(estado.filtroDataAberto ? estado.rascunhoData : estado.filtroData, false);
  document.querySelectorAll("#hist-data-atalhos .data-atalho").forEach((b) => {
    b.setAttribute("aria-pressed", String(b.dataset.preset === (estado.rascunhoData.preset || (estado.rascunhoData.inicio ? "" : "todos"))));
  });
}

function abrirFiltroData() {
  const painel = $("#hist-data-painel");
  if (!painel) return;
  clearTimeout(timerFecharData);
  estado.rascunhoData = copiarFiltroData(estado.filtroData);
  estado.filtroDataAberto = true;
  garantirCalendarioHistorico();
  sincronizarCalendarioComRascunho();
  desenharUiFiltroData();
  painel.hidden = false;
  painel.classList.remove("is-closing");
  if (!movimentoReduzido.matches) void painel.offsetHeight;
  painel.classList.add("is-open");
}

function fecharFiltroData(devolverFoco = false) {
  const painel = $("#hist-data-painel");
  if (!estado.filtroDataAberto) return;
  estado.filtroDataAberto = false;
  estado.rascunhoData = copiarFiltroData(estado.filtroData);
  desenharUiFiltroData();
  if (!painel) return;
  clearTimeout(timerFecharData);
  painel.classList.remove("is-open");
  if (movimentoReduzido.matches) {
    painel.hidden = true;
    painel.classList.remove("is-closing");
  } else {
    painel.classList.add("is-closing");
    timerFecharData = setTimeout(() => {
      painel.hidden = true;
      painel.classList.remove("is-closing");
    }, 160);
  }
  if (devolverFoco) $("#btn-filtrar-data")?.focus();
}

function renderizarListaHistorico() {
  const total = estado.historico.length;
  const totalProfundo = estado.historico.filter((i) => i.classificador === "profundo").length;
  const totalLlm = estado.historico.filter((i) => i.classificador === "llm").length;
  const totalRegras = estado.historico.filter((i) => i.classificador === "regras").length;
  $("#hist-modo-pills").replaceChildren(
    ...[
      ["todos", "Todas", total],
      ["profundo", "Profundo", totalProfundo],
      ["llm", "Normal", totalLlm],
      ["regras", "Rápido", totalRegras],
    ].map(([id, txt, n]) =>
      el(
        "button",
        { type: "button", class: "pill-btn", "data-hist-modo": id, "aria-pressed": String(estado.filtroModoHist === id) },
        txt,
        el("span", { class: "n", text: numero(n) }),
      ),
    ),
  );

  const filtrada = historicoFiltrado();
  const temFiltro = Boolean(estado.filtroData.inicio || estado.buscaHist.trim() || estado.filtroModoHist !== "todos");
  $("#hist-resumo").textContent = temFiltro ? `Exibindo ${numero(filtrada.length)} de ${plural(total, "análise", "análises")}` : plural(total, "análise", "análises");
  desenharUiFiltroData();

  if (!filtrada.length) {
    $("#hist-linhas").replaceChildren(
      el(
        "tr",
        { class: "tbl-vazia" },
        el(
          "td",
          { colspan: "7" },
          "Nenhuma análise encontrada com estes filtros. ",
          el("button", { type: "button", class: "lnk", "data-acao": "limpar-hist", text: "Limpar filtros" }),
        ),
      ),
    );
  } else {
    desenharLinhasHistorico($("#hist-linhas"), filtrada);
  }
  desenharBannerComparar($("#hist-comparar"), estado.historico);
}

async function desenharHistorico() {
  try {
    estado.historico = await buscarJson("/api/historico");
  } catch {
    $("#hist-sub").textContent = "Não consegui ler o histórico. Confira se o servidor está aberto.";
    return;
  }
  const vazio = estado.historico.length === 0;
  $("#hist-vazio").hidden = !vazio;
  $("#hist-filtros").hidden = vazio;
  $("#hist-tabela").hidden = vazio;
  $("#hist-sub").textContent = vazio ? "Nenhuma análise gravada." : `${plural(estado.historico.length, "análise gravada", "análises gravadas")} · selecione uma para abrir o ranking`;
  if (!vazio) renderizarListaHistorico();
}

$("#hist-busca")?.addEventListener("input", (e) => {
  estado.buscaHist = e.target.value;
  renderizarListaHistorico();
});
$("#hist-modo-pills")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-hist-modo]");
  if (!btn) return;
  estado.filtroModoHist = btn.dataset.histModo;
  renderizarListaHistorico();
});
$("#btn-filtrar-data")?.addEventListener("click", () => (estado.filtroDataAberto ? fecharFiltroData(false) : abrirFiltroData()));
$("#hist-data-painel")?.addEventListener("click", (e) => e.stopPropagation());
$("#hist-data-atalhos")?.addEventListener("click", (e) => {
  const btn = e.target.closest(".data-atalho");
  if (!btn) return;
  estado.rascunhoData = intervaloDoPreset(btn.dataset.preset);
  sincronizarCalendarioComRascunho();
  desenharUiFiltroData();
});
$("#btn-mes-inteiro")?.addEventListener("click", () => {
  garantirCalendarioHistorico();
  const ano = fpHistorico ? fpHistorico.currentYear : new Date().getFullYear();
  const mes = fpHistorico ? fpHistorico.currentMonth : new Date().getMonth();
  estado.rascunhoData = { inicio: chaveDataLocal(new Date(ano, mes, 1)), fim: chaveDataLocal(ultimoDiaDoMes(ano, mes)), preset: null };
  sincronizarCalendarioComRascunho();
  desenharUiFiltroData();
});
$("#btn-ano-inteiro")?.addEventListener("click", () => {
  garantirCalendarioHistorico();
  const ano = fpHistorico ? fpHistorico.currentYear : new Date().getFullYear();
  estado.rascunhoData = { inicio: chaveDataLocal(new Date(ano, 0, 1)), fim: chaveDataLocal(new Date(ano, 11, 31)), preset: null };
  sincronizarCalendarioComRascunho();
  desenharUiFiltroData();
});
$("#btn-limpar-data")?.addEventListener("click", () => {
  estado.filtroData = filtroDataPadrao();
  estado.rascunhoData = filtroDataPadrao();
  sincronizarCalendarioComRascunho();
  fecharFiltroData(false);
  renderizarListaHistorico();
});
$("#btn-aplicar-data")?.addEventListener("click", () => {
  estado.filtroData = copiarFiltroData(estado.rascunhoData);
  fecharFiltroData(false);
  renderizarListaHistorico();
});

document.querySelectorAll("#ultimas, #hist-linhas").forEach((corpo) =>
  corpo.addEventListener("click", (evento) => {
    if (evento.target.closest('[data-acao="limpar-hist"]')) {
      estado.buscaHist = "";
      if ($("#hist-busca")) $("#hist-busca").value = "";
      estado.filtroModoHist = "todos";
      estado.filtroData = filtroDataPadrao();
      estado.rascunhoData = filtroDataPadrao();
      return renderizarListaHistorico();
    }
    const linha = evento.target.closest("tr[data-id]");
    if (linha) irPara(`analisados/${encodeURIComponent(linha.dataset.id)}`);
  }),
);

// ---------- 3 & 4. Analisados · Ranking (#/analisados/<id>) ----------

const ALTURA_LINHA_LEAD = 60;
const FOLGA_LINHAS = 4;
let rafScrollTabela = 0;

function carregarAnaliseNaTelaRanking(analise) {
  estado.analiseId = analise.id || "local";
  estado.analiseAtual = analise;
  estado.ranking = analise.ranking || [];
  estado.contatosLocais = analise.contatos_locais || {};
  estado.modoDoRanking = analise.classificador;
  estado.metaDoRanking = { modelo: analise.modelo, versao_prompt: analise.versao_prompt };
  estado.doHistorico = analise.data;
  estado.nomeArquivo = analise.arquivo || "leads.csv";
  estado.buscaRank = "";
  if ($("#rank-busca")) $("#rank-busca").value = "";
  estado.ordemAval = "padrao";
  estado.filtros = filtrosPadrao();
  estado.rascunhoFiltros = filtrosPadrao();
  fecharFiltros(false);
  estado.detFechado = false;
  estado.selId = estado.ranking[0]?.lead_id ?? null;
  desenharRanking();
}

async function abrirAnalisePorId(id, navegar = true) {
  if (navegar) return irPara(`analisados/${encodeURIComponent(id)}`);
  try {
    const analise = await buscarJson(`/api/historico/${encodeURIComponent(id)}`);
    carregarAnaliseNaTelaRanking(analise);
    anunciar(`Análise de ${dataCurta(analise.data)} aberta, com ${analise.ranking.length} leads.`);
  } catch {
    $("#sub").textContent = "Não consegui abrir esta análise.";
    estado.ranking = [];
    desenharRanking();
  }
}

function listaFiltrada() {
  const f = estado.filtros;
  const q = estado.buscaRank.trim().toLowerCase();
  const base = (estado.ranking || []).filter((lead) => {
    if (q && !`${lead.empresa || ""} ${lead.categoria || ""} ${lead.bairro || ""} ${lead.cidade || ""}`.toLowerCase().includes(q)) return false;
    if (f.prioridade === "div") {
      if (!diverge(lead)) return false;
    } else if (f.prioridade !== "todos") {
      if (!(lead.bom_lead && lead.prioridade === Number(f.prioridade[1]))) return false;
    }
    if (f.site === "com" && !(lead.tem_site && !lead.site_so_rede_social)) return false;
    if (f.site === "sem" && lead.tem_site && !lead.site_so_rede_social) return false;
    if (f.nota === "alta" && !(lead.nota != null && lead.nota >= 4.5)) return false;
    if (f.nota === "baixa" && lead.nota != null && lead.nota >= 4.5) return false;
    if (f.status === "bons" && !lead.bom_lead) return false;
    if (f.status === "descartados" && lead.bom_lead) return false;
    if (f.contatos.includes("whatsapp") && !lead.tem_whatsapp) return false;
    if (f.contatos.includes("email") && !lead.tem_email) return false;
    if (f.contatos.includes("instagram") && !lead.tem_instagram) return false;
    return true;
  });
  if (estado.ordemAval === "desc") return [...base].sort((a, b) => (b.avaliacoes || 0) - (a.avaliacoes || 0));
  if (estado.ordemAval === "asc") return [...base].sort((a, b) => (a.avaliacoes || 0) - (b.avaliacoes || 0));
  return base;
}

function desenharKpisRanking() {
  const leads = estado.ranking || [];
  const llm = rankingUsaIa();
  const bons = leads.filter((l) => l.bom_lead).length;
  const pctBons = porcento(bons, leads.length);
  const divs = llm ? leads.filter(diverge).length : 0;
  const { enviados, cache, economizados } = contarUsoIaRanking(leads, llm);
  const duracao = estado.analiseAtual?.duracao_segundos;
  const mediaLead = formatarMediaPorLead(duracao, leads.length);

  const kpiBons = el(
    "button",
    { type: "button", class: `rkpi${estado.filtros.status === "bons" ? " ativo-filtro" : ""}` },
    el("div", { class: "rkpi-topo" }, el("span", { class: "rkpi-topo-esq", text: "Bons leads" }), iconeSvg("i-chevron-right")),
    el("div", { class: "rkpi-val" }, numero(bons), el("span", { class: "rkpi-pct", text: `${pctBons}%` })),
    el("div", { class: "kpi-barra" }, el("span", { style: `width:${pctBons}%` })),
    el("span", { class: "rkpi-sub", text: "Clique para filtrar" }),
  );
  kpiBons.addEventListener("click", () => {
    estado.filtros.status = estado.filtros.status === "bons" ? null : "bons";
    estado.rascunhoFiltros = copiarFiltros(estado.filtros);
    desenharRanking();
  });

  let kpiDiv;
  if (llm) {
    kpiDiv = el(
      "button",
      { type: "button", class: `rkpi${divs > 0 ? " destaque-azul" : ""}${estado.filtros.prioridade === "div" ? " ativo-filtro" : ""}` },
      el("div", { class: "rkpi-topo" }, el("span", { class: "rkpi-topo-esq" }, iconeSvg("i-alert-triangle"), "Divergências"), iconeSvg("i-chevron-right")),
      el("div", { class: "rkpi-val", text: numero(divs) }),
      el("span", { class: "rkpi-sub", text: divs > 0 ? "IA discorda das regras · revisar" : "IA e regras concordam em tudo" }),
    );
    kpiDiv.addEventListener("click", () => {
      estado.filtros.prioridade = estado.filtros.prioridade === "div" ? "todos" : "div";
      estado.rascunhoFiltros = copiarFiltros(estado.filtros);
      desenharRanking();
    });
  } else {
    kpiDiv = el(
      "div",
      { class: "rkpi" },
      el("div", { class: "rkpi-topo" }, el("span", { class: "rkpi-topo-esq" }, iconeSvg("i-alert-triangle"), "Divergências")),
      el("div", { class: "rkpi-val", text: "—" }),
      el("span", { class: "rkpi-sub", text: "só nos modos com IA" }),
    );
  }

  const subApi = !llm
    ? "modo regras, sem custo"
    : economizados > 0
      ? `${numero(economizados)} economizados · ${numero(cache)} do cache`
      : `de ${numero(estado.info?.pedidos_por_dia || 1000)}/dia · ${numero(cache)} do cache`;

  $("#metricas").replaceChildren(
    el(
      "div",
      { class: "rkpi" },
      el("div", { class: "rkpi-topo" }, el("span", { class: "rkpi-topo-esq", text: "Leads" })),
      el("div", { class: "rkpi-val", text: numero(leads.length) }),
      el("span", { class: "rkpi-sub", text: estado.nomeArquivo }),
    ),
    kpiBons,
    kpiDiv,
    el(
      "div",
      { class: "rkpi" },
      el("div", { class: "rkpi-topo" }, el("span", { class: "rkpi-topo-esq", text: "Leads na IA" })),
      el("div", { class: "rkpi-val", text: numero(enviados) }),
      el("span", { class: "rkpi-sub", text: subApi }),
    ),
    el(
      "div",
      { class: "rkpi" },
      el("div", { class: "rkpi-topo" }, el("span", { class: "rkpi-topo-esq" }, iconeSvg("i-clock"), "Tempo total")),
      el("div", { class: "rkpi-val", text: duracao != null ? formatarDuracao(duracao) : "—" }),
      el("span", { class: "rkpi-sub", text: mediaLead ? `média de ${mediaLead}` : "não registrado nesta análise" }),
    ),
  );
}

function desenharChipsRapidosRanking() {
  const leads = estado.ranking || [];
  const llm = rankingUsaIa();
  const f = estado.filtros;
  const semFiltros = contarFiltrosAtivos(f) === 0;
  const p1 = leads.filter((l) => l.bom_lead && l.prioridade === 1).length;
  const bons = leads.filter((l) => l.bom_lead).length;
  const divs = llm ? leads.filter(diverge).length : 0;
  const semSite = leads.filter((l) => !(l.tem_site && !l.site_so_rede_social)).length;

  const chip = (id, rotulo, contagem, ativo, dot = false) =>
    el(
      "button",
      { type: "button", class: "pill-btn", "data-quick": id, "aria-pressed": String(ativo) },
      dot ? el("span", { class: "dot-azul", "aria-hidden": "true" }) : null,
      rotulo,
      el("span", { class: "n", text: numero(contagem) }),
    );

  const itens = [chip("todos", "Todos", leads.length, semFiltros)];
  if (llm) {
    itens.push(
      chip("p1", "P1", p1, f.prioridade === "p1"),
      chip("bons", "Bons leads", bons, f.status === "bons"),
      chip("div", "Divergências", divs, f.prioridade === "div", true),
      chip("sem_site", "Sem site", semSite, f.site === "sem"),
    );
  } else {
    itens.push(chip("bons", "Bons leads", bons, f.status === "bons"));
  }
  $("#rank-chips-rapidos").replaceChildren(...itens);
}

let timerFecharFiltros = null;

function desenharFiltrosPopover() {
  const leads = estado.ranking || [];
  const llm = rankingUsaIa();
  const r = estado.rascunhoFiltros;
  const ativosAplicados = contarFiltrosAtivos(estado.filtros);
  const ativosMostrados = estado.filtrosAberto ? contarFiltrosAtivos(r) : ativosAplicados;

  const botao = $("#btn-filtrar");
  const badge = $("#filtro-badge");
  if (botao) {
    botao.setAttribute("aria-expanded", String(estado.filtrosAberto));
    botao.classList.toggle("aberto", estado.filtrosAberto);
    botao.classList.toggle("com-filtros", ativosAplicados > 0);
  }
  if (badge) {
    badge.hidden = ativosMostrados === 0;
    badge.textContent = numero(ativosMostrados);
  }
  const rotuloAtivos = $("#filtros-ativos");
  if (rotuloAtivos) rotuloAtivos.textContent = plural(contarFiltrosAtivos(r), "ativo", "ativos");

  const conta = (p) => leads.filter((l) => l.bom_lead && l.prioridade === p).length;
  const criarChip = (grupo, valor, rotulo, ativo, n = null) =>
    el(
      "button",
      { type: "button", class: "chip", "data-grupo": grupo, "data-valor": valor, "aria-pressed": String(ativo) },
      rotulo,
      n != null ? el("span", { class: "n", text: numero(n) }) : null,
    );
  const criarGrupo = (titulo, chips) => el("div", { class: "filtro-grupo" }, el("p", { class: "eyebrow", text: titulo }), el("div", { class: "filtro-chips" }, ...chips));

  const chipsPrio = [
    criarChip("prioridade", "todos", "Todos", r.prioridade === "todos", leads.length),
    criarChip("prioridade", "p1", "Prioridade 1", r.prioridade === "p1", conta(1)),
    criarChip("prioridade", "p2", "Prioridade 2", r.prioridade === "p2", conta(2)),
    criarChip("prioridade", "p3", "Prioridade 3", r.prioridade === "p3", conta(3)),
  ];
  if (llm) chipsPrio.push(criarChip("prioridade", "div", "Divergências", r.prioridade === "div", leads.filter(diverge).length));

  $("#filtros-corpo").replaceChildren(
    criarGrupo("Prioridades e divergências", chipsPrio),
    criarGrupo("Site", [criarChip("site", "com", "Tem site", r.site === "com"), criarChip("site", "sem", "Sem site", r.site === "sem")]),
    criarGrupo("Nota", [criarChip("nota", "alta", "Nota 4,5+", r.nota === "alta"), criarChip("nota", "baixa", "Nota 4,5-", r.nota === "baixa")]),
    criarGrupo("Status do lead", [
      criarChip("status", "bons", "Bons leads", r.status === "bons", leads.filter((l) => l.bom_lead).length),
      criarChip("status", "descartados", "Descartados", r.status === "descartados"),
    ]),
    criarGrupo("Contato", [
      criarChip("contatos", "whatsapp", "Com WhatsApp", r.contatos.includes("whatsapp")),
      criarChip("contatos", "email", "Com e-mail", r.contatos.includes("email")),
      criarChip("contatos", "instagram", "Com Instagram", r.contatos.includes("instagram")),
    ]),
  );
}

function posicionarPainelFiltros() {
  const painel = $("#filtros-painel");
  const botao = $("#btn-filtrar");
  if (!painel || !botao || painel.hidden) return;
  const r = botao.getBoundingClientRect();
  painel.classList.toggle("acima", window.innerHeight - r.bottom < 360 && r.top > window.innerHeight - r.bottom);
}

function abrirFiltros() {
  const painel = $("#filtros-painel");
  if (!painel) return;
  clearTimeout(timerFecharFiltros);
  estado.rascunhoFiltros = copiarFiltros(estado.filtros);
  estado.filtrosAberto = true;
  desenharFiltrosPopover();
  painel.hidden = false;
  painel.classList.remove("is-closing");
  posicionarPainelFiltros();
  if (!movimentoReduzido.matches) void painel.offsetHeight;
  painel.classList.add("is-open");
}

function fecharFiltros(devolverFoco = false) {
  const painel = $("#filtros-painel");
  if (!estado.filtrosAberto) return;
  estado.filtrosAberto = false;
  estado.rascunhoFiltros = copiarFiltros(estado.filtros);
  desenharFiltrosPopover();
  if (!painel) return;
  clearTimeout(timerFecharFiltros);
  painel.classList.remove("is-open");
  if (movimentoReduzido.matches) {
    painel.hidden = true;
    painel.classList.remove("is-closing");
  } else {
    painel.classList.add("is-closing");
    timerFecharFiltros = setTimeout(() => {
      painel.hidden = true;
      painel.classList.remove("is-closing");
    }, 160);
  }
  if (devolverFoco) $("#btn-filtrar")?.focus();
}

function aplicarFiltros() {
  estado.filtros = copiarFiltros(estado.rascunhoFiltros);
  fecharFiltros(false);
  desenharRanking();
}

function limparFiltros() {
  estado.filtros = filtrosPadrao();
  estado.rascunhoFiltros = filtrosPadrao();
  estado.buscaRank = "";
  if ($("#rank-busca")) $("#rank-busca").value = "";
  fecharFiltros(false);
  desenharRanking();
}

function criarLinhaLead(lead) {
  const llm = rankingUsaIa();
  const sel = lead.lead_id === estado.selId;
  const st = STATUS_META[lead.status_comercial || "nao_contatado"] || STATUS_META.nao_contatado;
  const celNome = el("td", { class: "nm" }, el("button", { type: "button", title: lead.empresa, text: lead.empresa }), el("small", { text: `${lead.categoria} · ${lead.bairro}` }));
  const celPrio = el("td", {}, el("span", { class: `prio p${lead.prioridade}`, text: `P${lead.prioridade}` }));
  const celNota = el("td", {}, el("span", { class: "nota-cell" }, iconeSvg("i-star"), nota(lead.nota)));
  const celAval = el("td", { class: "num r", text: numero(lead.avaliacoes) });
  const celStatus = el("td", {}, el("span", { class: `status-dot ${st.classe}`.trim(), text: st.texto }));

  if (llm) {
    const oferta = lead.bom_lead ? OFERTA_META[lead.tipo_oferta] || "Proposta de site" : "Descartar";
    const celContato = lead.tem_whatsapp
      ? el("td", {}, el("span", { class: "contato-cell wa" }, iconeSvg("i-message-circle"), "WhatsApp"))
      : lead.tipo_telefone
        ? el("td", {}, el("span", { class: "contato-cell" }, iconeSvg("i-phone"), "Telefone"))
        : el("td", {}, el("span", { class: "contato-cell", text: "— Sem contato" }));
    const celRegras = diverge(lead)
      ? el("td", {}, el("span", { class: "badge b-diverge" }, iconeSvg("i-alert-triangle"), "Diverge"))
      : el("td", {}, el("span", { class: "concorda-cell" }, iconeSvg("i-check"), "Concorda"));
    return el("tr", { class: `lead-row${sel ? " sel" : ""}`, "data-id": lead.lead_id, "aria-current": String(sel) }, celNome, celPrio, el("td", { text: oferta }), celContato, celNota, celAval, celRegras, celStatus);
  }

  const celVeredito = lead.bom_lead
    ? el("td", {}, el("span", { class: "badge b-sim" }, iconeSvg("i-check"), "Bom lead"))
    : el("td", {}, el("span", { class: "badge b-nao", text: "Descartar" }));
  const siteProprio = lead.tem_site && !lead.site_so_rede_social;
  return el("tr", { class: `lead-row${sel ? " sel" : ""}`, "data-id": lead.lead_id, "aria-current": String(sel) }, celNome, celPrio, celVeredito, el("td", { text: siteProprio ? "Tem site" : "Sem site" }), celNota, celAval, celStatus);
}

let ultimaJanela = { inicio: -1, fim: -1, total: -1, modo: null };

function renderizarJanelaTabela(forcar = false) {
  const corpo = $("#linhas");
  const wrap = $("#resultado .tbl-wrap");
  if (!corpo || !wrap) return;
  const lista = estado.filtrados;
  const cols = rankingUsaIa() ? 8 : 7;

  if (!lista.length) {
    ultimaJanela = { inicio: 0, fim: 0, total: 0, modo: estado.modoDoRanking };
    corpo.replaceChildren(
      el(
        "tr",
        { class: "tbl-vazia" },
        el(
          "td",
          { colspan: String(cols) },
          "Nenhum lead corresponde aos filtros selecionados. ",
          el("button", { type: "button", class: "lnk", "data-acao": "limpar-filtros", text: "Limpar filtros" }),
        ),
      ),
    );
    return;
  }

  const alturaVisivel = wrap.clientHeight || 520;
  const scrollTop = wrap.scrollTop || 0;
  const inicio = Math.max(0, Math.floor(scrollTop / ALTURA_LINHA_LEAD) - FOLGA_LINHAS);
  const fim = Math.min(lista.length, Math.ceil((scrollTop + alturaVisivel) / ALTURA_LINHA_LEAD) + FOLGA_LINHAS);

  if (!forcar && ultimaJanela.inicio === inicio && ultimaJanela.fim === fim && ultimaJanela.total === lista.length && ultimaJanela.modo === estado.modoDoRanking) return;
  ultimaJanela = { inicio, fim, total: lista.length, modo: estado.modoDoRanking };

  const filhos = [];
  if (inicio > 0) filhos.push(el("tr", { class: "tbl-spacer", "aria-hidden": "true" }, el("td", { colspan: String(cols), style: `--h:${inicio * ALTURA_LINHA_LEAD}px` })));
  for (let i = inicio; i < fim; i++) filhos.push(criarLinhaLead(lista[i]));
  const sobra = lista.length - fim;
  if (sobra > 0) filhos.push(el("tr", { class: "tbl-spacer", "aria-hidden": "true" }, el("td", { colspan: String(cols), style: `--h:${sobra * ALTURA_LINHA_LEAD}px` })));
  corpo.replaceChildren(...filhos);
}

$("#resultado .tbl-wrap")?.addEventListener(
  "scroll",
  () => {
    if (rafScrollTabela) return;
    rafScrollTabela = requestAnimationFrame(() => {
      rafScrollTabela = 0;
      renderizarJanelaTabela(false);
    });
  },
  { passive: true },
);

function desenharRanking() {
  const leads = estado.ranking || [];
  const llm = rankingUsaIa();
  const meta = estado.metaDoRanking || {};
  const modoTxt =
    estado.modoDoRanking === "profundo"
      ? `IA Profundo · prompt ${meta.versao_prompt || "v6"}`
      : llm
        ? `IA Normal · prompt ${meta.versao_prompt || "v5"}`
        : "Regras · Rápido";
  const dur = estado.analiseAtual?.duracao_segundos;
  const mediaSub = formatarMediaPorLead(dur, leads.length);
  const trechoTempo = dur != null ? ` · durou ${formatarDuracao(dur)}${mediaSub ? ` (${mediaSub})` : ""}` : "";
  $("#sub").textContent = `${estado.nomeArquivo} · ${plural(leads.length, "lead", "leads")} · ${modoTxt}${estado.doHistorico ? ` · ${dataCurta(estado.doHistorico)}` : ""}${trechoTempo}`;

  const avisoEx = $("#aviso-exemplo");
  if (avisoEx) {
    const ehEx = estado.nomeArquivo === "leads_ficticios.csv";
    avisoEx.hidden = !ehEx;
    if (ehEx) avisoEx.replaceChildren(el("b", { text: "DADOS DE TESTE" }), " Estas 30 empresas não são reais. Foram criadas apenas para testar o Vitra.");
  }

  desenharKpisRanking();
  desenharChipsRapidosRanking();
  desenharFiltrosPopover();

  const setaAval = estado.ordemAval === "asc" ? " ↑" : " ↓";
  const colunas = llm
    ? [["Lead"], ["Prio"], ["Oportunidade"], ["Contato"], ["Nota"], [`Avaliações${setaAval}`, "r ordenavel", "aval"], ["IA × Regras"], ["Status"]]
    : [["Lead"], ["Prio"], ["Veredito"], ["Site"], ["Nota"], [`Avaliações${setaAval}`, "r ordenavel", "aval"], ["Status"]];
  $("#cabecalho").replaceChildren(
    ...colunas.map(([rotulo, classe, ord]) => el("th", { scope: "col", class: classe || "", "data-ord": ord || null, text: rotulo })),
  );

  estado.filtrados = listaFiltrada();
  if (!estado.detFechado && estado.selId && !estado.filtrados.some((l) => l.lead_id === estado.selId)) {
    estado.selId = estado.filtrados[0]?.lead_id ?? null;
  }
  const resumo = $("#bar-resumo");
  if (resumo) {
    resumo.textContent =
      estado.filtrados.length === leads.length
        ? `Mostrando ${numero(leads.length)} de ${plural(leads.length, "lead", "leads")}`
        : `Mostrando ${numero(estado.filtrados.length)} de ${plural(leads.length, "lead", "leads")} (filtrados)`;
  }

  const wrap = $("#resultado .tbl-wrap");
  if (wrap) wrap.scrollTop = 0;
  renderizarJanelaTabela(true);
  desenharDetalhe(false);
  atualizarVisibilidadeDetalhe(false);
}

// ---------- Painel lateral de detalhe (60 fps + ações de prospecção) ----------

let animGaveta = null;
const animacoesAcc = new WeakMap();

function atualizarVisibilidadeDetalhe(animar = false) {
  const app = $("#rank-shell");
  const painel = $("#det");
  if (!app || !painel) return;
  const fechar = estado.detFechado;
  if (animGaveta) {
    animGaveta.cancel();
    animGaveta = null;
    painel.classList.remove("animando-gaveta");
  }
  if (!animar || movimentoReduzido.matches || typeof painel.animate !== "function" || app.getBoundingClientRect().width <= 900) {
    app.classList.toggle("det-fechado", fechar);
    painel.inert = fechar;
    painel.setAttribute("aria-hidden", String(fechar));
    return;
  }
  const curva = "cubic-bezier(0.22, 1, 0.36, 1)";
  painel.classList.add("animando-gaveta");
  if (!fechar) {
    app.classList.remove("det-fechado");
    painel.inert = false;
    painel.setAttribute("aria-hidden", "false");
    const anim = painel.animate([{ transform: "translate3d(24px,0,0)", opacity: 0 }, { transform: "translate3d(0,0,0)", opacity: 1 }], { duration: 220, easing: curva });
    animGaveta = anim;
    anim.onfinish = () => {
      if (animGaveta !== anim) return;
      animGaveta = null;
      painel.classList.remove("animando-gaveta");
    };
  } else {
    painel.inert = true;
    painel.setAttribute("aria-hidden", "true");
    const anim = painel.animate([{ transform: "translate3d(0,0,0)", opacity: 1 }, { transform: "translate3d(22px,0,0)", opacity: 0 }], { duration: 170, easing: curva });
    animGaveta = anim;
    anim.onfinish = () => {
      if (animGaveta !== anim) return;
      animGaveta = null;
      painel.classList.remove("animando-gaveta");
      app.classList.add("det-fechado");
    };
  }
}

function fecharDetalhe(anunciarTexto = true) {
  if (!estado.ranking) return;
  estado.selId = null;
  estado.detFechado = true;
  const selAnterior = $("#linhas tr.sel");
  if (selAnterior) {
    selAnterior.classList.remove("sel");
    selAnterior.setAttribute("aria-current", "false");
  }
  atualizarVisibilidadeDetalhe(true);
  if (anunciarTexto) anunciar("Painel de detalhes fechado.");
}

function alternarSecaoDetalhe(secao, btn) {
  const chave = secao.dataset.secao;
  const painel = secao.querySelector(".det-acc-panel");
  const corpo = secao.querySelector(".det-acc-body");
  if (!painel || !corpo) return;

  const abrir = secao.dataset.open !== "true";
  estado.detSecoes[chave] = abrir;
  secao.dataset.open = String(abrir);
  btn.setAttribute("aria-expanded", String(abrir));

  const anteriores = animacoesAcc.get(secao);
  const alturaAtual = painel.hidden ? 0 : painel.getBoundingClientRect().height;
  const opacidadeAtual = painel.hidden ? 0 : Number(getComputedStyle(corpo).opacity) || (abrir ? 0 : 1);
  if (anteriores) {
    anteriores.forEach((anim) => anim.cancel());
    animacoesAcc.delete(secao);
  }
  if (movimentoReduzido.matches || typeof painel.animate !== "function") {
    painel.hidden = !abrir;
    return;
  }
  secao.classList.add("animando-acc");
  if (abrir) painel.hidden = false;
  const alturaAlvo = abrir ? corpo.offsetHeight : 0;
  const curva = "cubic-bezier(0.22, 1, 0.36, 1)";
  const animAltura = painel.animate([{ height: `${alturaAtual}px` }, { height: `${alturaAlvo}px` }], { duration: abrir ? 240 : 185, easing: curva });
  const animCorpo = corpo.animate(
    abrir ? [{ opacity: opacidadeAtual, transform: "translate3d(0,-5px,0)" }, { opacity: 1, transform: "translate3d(0,0,0)" }] : [{ opacity: opacidadeAtual, transform: "translate3d(0,0,0)" }, { opacity: 0, transform: "translate3d(0,-4px,0)" }],
    { duration: abrir ? 210 : 135, easing: curva },
  );
  animacoesAcc.set(secao, [animAltura, animCorpo]);
  animAltura.onfinish = () => {
    if (animacoesAcc.get(secao)?.[0] !== animAltura) return;
    animacoesAcc.delete(secao);
    secao.classList.remove("animando-acc");
    if (!abrir) painel.hidden = true;
  };
}

function linkWhatsappDoLead(lead) {
  const c = estado.contatosLocais?.[lead.lead_id] || {};
  const direto = urlSegura(c.link_whatsapp);
  if (direto) return direto;
  const digitos = (c.whatsapp || "").replace(/\D/g, "");
  if (digitos.length >= 10) return `https://wa.me/${digitos.startsWith("55") ? digitos : `55${digitos}`}`;
  return null;
}

function abordagemAtivaDoLead(lead) {
  if (lead?.abordagens && typeof lead.abordagens === "object") {
    return lead.abordagens[estado.abTab] || lead.abordagens.curta || lead.gancho_abordagem || "";
  }
  return lead?.gancho_abordagem || "";
}

function abrirWhatsappDoLead(lead) {
  const url = linkWhatsappDoLead(lead);
  if (!url) return anunciar("Este lead não tem link de WhatsApp salvo localmente.");
  const textoMsg = estado.abTab === "audio_30s" ? (lead.abordagens?.curta || lead.gancho_abordagem || "") : abordagemAtivaDoLead(lead);
  const msg = textoMsg ? `${url}${url.includes("?") ? "&" : "?"}text=${encodeURIComponent(textoMsg)}` : url;
  window.open(msg, "_blank", "noopener,noreferrer");
}

async function copiarTexto(texto, botao, rotuloOriginal = "Copiar") {
  if (!texto) return;
  try {
    await navigator.clipboard.writeText(texto);
  } catch {
    return anunciar("Não consegui copiar automaticamente.");
  }
  if (botao) {
    const span = botao.querySelector("span") || botao;
    span.textContent = "Copiado!";
    setTimeout(() => (span.textContent = rotuloOriginal), 1600);
  }
  anunciar("Texto copiado.");
}

async function alterarStatusComercial(lead, novoStatus) {
  lead.status_comercial = novoStatus;
  renderizarJanelaTabela(true);
  desenharDetalhe(false);
  anunciar(`Status atualizado para ${STATUS_META[novoStatus].texto}.`);
  if (estado.analiseId && estado.analiseId !== "local") {
    try {
      await buscarJson(`/api/historico/${encodeURIComponent(estado.analiseId)}/leads/${encodeURIComponent(lead.lead_id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: novoStatus }),
      });
    } catch {
      anunciar("Status atualizado na tela, mas não consegui gravar no arquivo.");
    }
  }
}

async function regenerarAbordagemLead(lead, botao) {
  if (!estado.analiseId || estado.analiseId === "local") return anunciar("Salve a análise no histórico para regenerar.");
  botao.disabled = true;
  const span = botao.querySelector("span");
  if (span) span.textContent = "Regenerando…";
  try {
    const resp = await buscarJson(`/api/historico/${encodeURIComponent(estado.analiseId)}/leads/${encodeURIComponent(lead.lead_id)}/regenerar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chave: chaveDigitada() }),
    });
    Object.assign(lead, resp.lead);
    desenharDetalhe(false);
    renderizarJanelaTabela(true);
    anunciar("Abordagem regenerada pela IA.");
  } catch (erro) {
    anunciar(erro.message);
    if (span) span.textContent = "Erro · tentar de novo";
    botao.disabled = false;
  }
}

function desenharDetalhe(animarTroca = true) {
  const painel = $("#det");
  const lista = estado.filtrados || [];
  const idx = lista.findIndex((item) => item.lead_id === estado.selId);
  const lead = idx >= 0 ? lista[idx] : estado.ranking?.find((item) => item.lead_id === estado.selId);
  if (!lead) {
    return painel.replaceChildren(el("div", { class: "det-conteudo" }, el("p", { class: "det-vazio", text: "Selecione um lead na tabela para ver os detalhes." })));
  }

  const llm = rankingUsaIa();
  const contato = estado.contatosLocais?.[lead.lead_id] || {};
  const waUrl = linkWhatsappDoLead(lead);
  const siteUrl = urlSegura(contato.site_url);
  const mapsUrl = urlSegura(contato.google_maps_url);
  const statusAtual = lead.status_comercial || "nao_contatado";
  const textoAbordagem = abordagemAtivaDoLead(lead);
  const textoCopia = textoAbordagem || `${lead.empresa} — ${lead.motivo}`;

  const btnFechar = el("button", { type: "button", class: "btn-icon", id: "btn-fechar-det", "aria-label": "Fechar detalhes", title: "Fechar (Esc)" }, iconeSvg("i-x"));
  const btnAnt = el("button", { type: "button", class: "btn-icon", id: "btn-det-ant", "aria-label": "Lead anterior", disabled: idx <= 0 }, iconeSvg("i-arrow-up"));
  const btnProx = el("button", { type: "button", class: "btn-icon", id: "btn-det-prox", "aria-label": "Próximo lead", disabled: idx < 0 || idx >= lista.length - 1 }, iconeSvg("i-arrow-down"));

  const btnWa = el("button", { type: "button", class: "btn btn-pri", disabled: !waUrl, title: waUrl ? "Abrir conversa no WhatsApp (W)" : "Sem link de WhatsApp salvo para esta análise" }, iconeSvg("i-message-circle"), "Abrir WhatsApp");
  btnWa.addEventListener("click", () => abrirWhatsappDoLead(lead));

  const btnCopiar = el("button", { type: "button", class: "btn btn-sec" }, iconeSvg("i-copy"), el("span", { text: "Copiar" }));
  btnCopiar.addEventListener("click", () => copiarTexto(textoCopia, btnCopiar, "Copiar"));

  const proxStatus = statusAtual === "nao_contatado" ? "contatado" : statusAtual === "contatado" ? "respondeu" : "nao_contatado";
  const rotuloStatus = statusAtual === "contatado" ? "Marcar como respondeu" : statusAtual === "respondeu" ? "Respondeu ✓" : "Marcar como contatado";
  const btnContatado = el("button", { type: "button", class: `btn btn-sec${statusAtual === "contatado" || statusAtual === "respondeu" ? " btn-status-ativo" : ""}` }, iconeSvg("i-check"), rotuloStatus);
  btnContatado.addEventListener("click", () => alterarStatusComercial(lead, proxStatus));

  const btnDescartar = el("button", { type: "button", class: `btn btn-sec${statusAtual === "descartado" ? " btn-descartar-ativo" : ""}` }, iconeSvg("i-ban"), statusAtual === "descartado" ? "Descartado" : "Descartar");
  btnDescartar.addEventListener("click", () => alterarStatusComercial(lead, statusAtual === "descartado" ? "nao_contatado" : "descartado"));

  const cardContatos = el(
    "div",
    { class: "det-contatos" },
    el(
      "div",
      { class: "det-contato-row" },
      el("span", { class: "det-contato-k wa" }, iconeSvg("i-message-circle"), "WhatsApp"),
      contato.whatsapp
        ? waUrl
          ? el("a", { class: "det-contato-v", href: waUrl, target: "_blank", rel: "noopener noreferrer" }, contato.whatsapp, iconeSvg("i-external-link"))
          : el("span", { class: "det-contato-v", text: contato.whatsapp })
        : el("span", { class: "det-contato-v indisp", text: lead.tem_whatsapp ? "Disponível no CSV" : "Não informado" }),
    ),
    el(
      "div",
      { class: "det-contato-row" },
      el("span", { class: "det-contato-k" }, iconeSvg("i-globe"), "Site"),
      siteUrl
        ? el("a", { class: "det-contato-v", href: siteUrl, target: "_blank", rel: "noopener noreferrer" }, rotuloUrl(siteUrl), iconeSvg("i-external-link"))
        : el("span", { class: "det-contato-v indisp", text: lead.tem_site && !lead.site_so_rede_social ? "Tem site próprio" : "Sem site próprio" }),
    ),
    el(
      "div",
      { class: "det-contato-row" },
      el("span", { class: "det-contato-k" }, iconeSvg("i-map-pin"), "Google Maps"),
      mapsUrl
        ? el("a", { class: "det-contato-v", href: mapsUrl, target: "_blank", rel: "noopener noreferrer" }, "Ver no mapa", iconeSvg("i-external-link"))
        : el("span", { class: "det-contato-v indisp", text: "Sem link salvo" }),
    ),
  );

  const secaoAcc = (chave, titulo, metaTag, ...filhos) => {
    const aberto = Boolean(estado.detSecoes[chave]);
    const idPainel = `det-sec-${chave}`;
    return el(
      "section",
      { class: "det-s det-acc", "data-secao": chave, "data-open": String(aberto) },
      el(
        "button",
        { type: "button", class: "det-acc-btn", "aria-expanded": String(aberto), "aria-controls": idPainel },
        el("span", { class: "det-acc-titulo" }, titulo, metaTag ? el("span", { class: `det-acc-meta ${metaTag.classe || ""}`.trim(), text: metaTag.texto }) : null),
        iconeSvg("i-chevron-down", "ic det-acc-seta"),
      ),
      el("div", { class: "det-acc-panel", id: idPainel, hidden: !aberto }, el("div", { class: "det-acc-body" }, ...filhos)),
    );
  };

  const sinaisC1 = [];
  if (lead.is_rede) sinaisC1.push(el("span", { class: "badge b-rede", text: `Rede/Franquia (${numero(lead.unidades_no_csv || 2)} unid.)` }));
  if (lead.benchmark_fato) sinaisC1.push(el("span", { class: "badge b-bench", text: lead.benchmark_fato }));
  if (lead.email_gratuito_com_site) sinaisC1.push(el("span", { class: "badge b-rede", text: "E-mail gratuito c/ site" }));
  if (lead.origem_veredito === "regras_prefiltro") sinaisC1.push(el("span", { class: "badge b-econ", text: "Filtrado por regras · 0 tokens" }));
  if (lead.origem_veredito === "short_circuit_saturado") sinaisC1.push(el("span", { class: "badge b-econ", text: "Site maduro · 0 tokens" }));
  if (lead.origem_veredito === "triagem_fora_top60") sinaisC1.push(el("span", { class: "badge b-bench", text: "Fora do Top 60 · 0 tokens" }));
  if (!llm && lead.score_rapido != null) sinaisC1.push(el("span", { class: "badge b-bench", text: `Score ${lead.score_rapido}/100` }));

  const podeAuditoria = llm && estado.analiseId && estado.analiseId !== "local";
  const btnAuditoria = podeAuditoria
    ? el(
        "a",
        {
          class: "btn btn-sec btn-auditoria",
          href: `/api/historico/${encodeURIComponent(estado.analiseId)}/leads/${encodeURIComponent(lead.lead_id)}/auditoria`,
          target: "_blank",
          rel: "noopener noreferrer",
        },
        iconeSvg("i-file-text"),
        "Mini-Auditoria (PDF / HTML)",
      )
    : null;

  const partes = [
    el("div", { class: "det-topo-bar" }, btnFechar, el("div", { class: "det-nav-dir" }, el("span", { text: idx >= 0 ? `${idx + 1} de ${lista.length}` : "" }), btnAnt, btnProx)),
    el(
      "div",
      { class: "det-h" },
      el("h2", { text: lead.empresa }),
      el("div", { class: "loc", text: `${lead.categoria} · ${lead.bairro} · ${lead.cidade}/${lead.uf}` }),
      el(
        "div",
        { class: "det-badges" },
        el("span", { class: `prio p${lead.prioridade}`, text: `P${lead.prioridade}` }),
        lead.bom_lead ? el("span", { class: "badge b-sim" }, iconeSvg("i-check"), "Bom lead") : el("span", { class: "badge b-nao", text: "Descartar" }),
        llm && lead.bom_lead && lead.tipo_oferta ? el("span", { class: "badge b-oferta", text: OFERTA_META[lead.tipo_oferta] || lead.tipo_oferta }) : null,
      ),
      sinaisC1.length ? el("div", { class: "det-sinais-c1" }, ...sinaisC1) : null,
    ),
    el(
      "div",
      { class: "det-acoes" },
      el("div", { class: "det-acoes-row" }, btnWa, btnCopiar),
      el("div", { class: "det-acoes-row duplo" }, btnContatado, btnDescartar),
      btnAuditoria,
    ),
    cardContatos,
  ];

  if (llm) {
    if (textoAbordagem) {
      const btnRegen = el("button", { type: "button", class: "btn-regen" }, iconeSvg("i-refresh-cw"), el("span", { text: "Regenerar" }));
      btnRegen.addEventListener("click", () => regenerarAbordagemLead(lead, btnRegen));
      const temVariacoes = Boolean(lead.abordagens && (lead.abordagens.consultiva || lead.abordagens.audio_30s));
      const abas = temVariacoes
        ? el(
            "div",
            { class: "ab-tabs", role: "tablist", "aria-label": "Variações de abordagem" },
            ...[
              ["curta", "Curta"],
              ["consultiva", "Consultiva"],
              ["audio_30s", "Áudio 30s"],
            ].map(([idTab, rot]) => {
              const btnTab = el("button", { type: "button", class: "ab-tab", role: "tab", "aria-selected": String(estado.abTab === idTab), text: rot });
              btnTab.addEventListener("click", () => {
                estado.abTab = idTab;
                desenharDetalhe(false);
              });
              return btnTab;
            }),
          )
        : null;
      const rotuloCanal = temVariacoes && estado.abTab === "audio_30s" ? "Roteiro de áudio (30s)" : lead.tem_whatsapp ? "WhatsApp" : "Contato";
      partes.push(
        el(
          "div",
          { class: "det-bloco" },
          el("div", { class: "det-bloco-topo" }, el("p", { class: "eyebrow", text: `Abordagem sugerida · ${rotuloCanal}` }), btnRegen),
          abas,
          el("div", { class: "abordagem-card", text: textoAbordagem }),
        ),
      );
    }
    if (lead.tese_venda) {
      partes.push(
        el(
          "div",
          { class: "det-bloco" },
          el("p", { class: "eyebrow ic-eyebrow" }, iconeSvg("i-sparkles"), "Tese de venda"),
          el("p", { class: "tese-card", text: lead.tese_venda }),
        ),
      );
    }
    if (Array.isArray(lead.melhorias_top3) && lead.melhorias_top3.length) {
      partes.push(
        el(
          "div",
          { class: "det-bloco" },
          el("p", { class: "eyebrow", text: "Top 3 melhorias prioritárias" }),
          el(
            "ol",
            { class: "top3-det" },
            ...lead.melhorias_top3.slice(0, 3).map((m, i) => el("li", {}, el("span", { class: "num", text: String(i + 1) }), el("span", { text: m }))),
          ),
        ),
      );
    }
    partes.push(
      el(
        "div",
        { class: "det-bloco" },
        el("p", { class: "eyebrow ic-eyebrow" }, iconeSvg("i-sparkles"), lead.bom_lead ? "Por que é um bom lead" : "Motivo da classificação"),
        el("p", { class: "motivo-texto", text: lead.motivo }),
      ),
    );
    if (lead.tecnico && Object.keys(lead.tecnico).length) {
      const t = lead.tecnico;
      const classePs = (v) => (v == null ? "" : v >= 85 ? "bom" : v >= 50 ? "medio" : "baixo");
      const psItens = [
        ["Desempenho", t.ps_performance],
        ["SEO técnico", t.ps_seo],
        ["Acessibilidade", t.ps_accessibility],
        ["Boas práticas", t.ps_best_practices],
      ].filter(([, v]) => v != null);
      const blocoPs = psItens.length
        ? el(
            "div",
            { class: "ps-grid" },
            ...psItens.map(([rot, val]) =>
              el("div", { class: "ps-card" }, el("span", { text: rot }), el("strong", { class: classePs(val), text: `${val}/100` })),
            ),
          )
        : null;
      const rastreadores = [
        t.tem_meta_pixel && "Meta Pixel",
        t.tem_gtm && "GTM",
        t.tem_google_ads && "Google Ads",
        t.tem_ga4 && "GA4",
      ].filter(Boolean);
      const convTxt = { 1: "1 · Formulário / estático", 2: "2 · WhatsApp direto", 3: "3 · Agendamento / checkout" }[t.nivel_conversao] || "—";
      const linhasTec = [];
      const addTec = (k, v) => {
        if (v !== undefined && v !== null && v !== "") linhasTec.push(el("dt", { text: k }), el("dd", { text: String(v) }));
      };
      addTec("CMS / Plataforma", t.cms || "Não identificado");
      if (t.ssl_ok !== undefined) addTec("Certificado SSL", t.ssl_ok ? "Ativo" : "Ausente");
      if (t.tem_meta_pixel !== undefined) addTec("Rastreamento", rastreadores.length ? rastreadores.join(", ") : "Nenhum detectado");
      if (t.chatbot) addTec("Chatbot", t.chatbot);
      if (t.seo_local_ok !== undefined) addTec("SEO local (título/H1)", t.seo_local_ok ? "Cidade/bairro presente" : "Ausente");
      if (t.ano_copyright != null) addTec("Copyright", `${t.ano_copyright}${t.site_desatualizado ? " (desatualizado)" : ""}`);
      if (t.tem_lgpd !== undefined) addTec("LGPD / Privacidade", t.tem_lgpd ? "Detectado" : "Ausente");
      if (t.tem_prova_social !== undefined) addTec("Prova social", t.tem_prova_social ? "Detectada" : "Ausente");
      if (t.nivel_conversao != null) addTec("Fluxo de conversão", convTxt);
      if (t.dns_provedor_ns) addTec("DNS / Hospedagem", t.dns_provedor_ns);
      if (t.tem_email_corporativo_mx !== undefined) {
        addTec("E-mail corporativo (MX)", t.tem_email_corporativo_mx ? t.dns_provedor_mx || "Configurado" : "Sem registro MX");
      }
      if (t.links_testados) {
        addTec("Links internos", t.links_quebrados ? `${t.links_quebrados} quebrado(s) de ${t.links_testados}` : `${t.links_testados} saudáveis`);
      }
      if (t.wp_ultimo_post_ano != null) addTec("WordPress (último post)", String(t.wp_ultimo_post_ano));
      if (t.lcp_s != null) addTec("LCP (carregamento)", `${String(t.lcp_s).replace(".", ",")} s`);
      if (t.cls != null) addTec("CLS (estabilidade)", String(t.cls).replace(".", ","));
      const metaTagTec = t.ps_performance != null ? { texto: `PS ${t.ps_performance}` } : t.cms ? { texto: t.cms } : { texto: "HTML" };
      partes.push(secaoAcc("tecnico", "Raio-X Técnico & PageSpeed", metaTagTec, blocoPs, el("dl", {}, ...linhasTec)));
    }
    if (Array.isArray(lead.lacunas) && lead.lacunas.length) {
      partes.push(secaoAcc("lacunas", "Pontos de atenção", { texto: numero(lead.lacunas.length) }, el("ul", { class: "lacunas" }, ...lead.lacunas.map((p) => el("li", { text: p })))));
    }
    partes.push(
      secaoAcc(
        "comparacao",
        "IA e regras",
        diverge(lead) ? { texto: "Diverge", classe: "alerta" } : { texto: "Concorda" },
        el(
          "div",
          { class: "cmp" },
          el("div", {}, el("div", { class: "who", text: "IA" }), el("div", { class: "cmp-row" }, el("span", { class: `prio p${lead.prioridade}`, text: `P${lead.prioridade}` }), el("span", { class: `badge ${lead.bom_lead ? "b-sim" : "b-nao"}`, text: lead.bom_lead ? "Bom lead" : "Descartar" }))),
          el("div", {}, el("div", { class: "who", text: "Regras" }), el("div", { class: "cmp-row" }, lead.prioridade_regras != null ? el("span", { class: `prio p${lead.prioridade_regras}`, text: `P${lead.prioridade_regras}` }) : null, el("span", { class: `badge ${lead.bom_lead_regras ? "b-sim" : "b-nao"}`, text: lead.bom_lead_regras ? "Bom lead" : "Descartar" })), el("div", { class: "rule", text: lead.motivo_regras })),
        ),
      ),
      secaoAcc(
        "dados",
        "Dados enviados à IA",
        { texto: numero((estado.info?.campos_para_llm || []).length) },
        el(
          "dl",
          {},
          ...(estado.info?.campos_para_llm || []).flatMap((campo) => {
            const v = lead[campo];
            const txt = typeof v === "boolean" ? simNao(v) : campo === "nota" ? nota(v) : v === "" || v == null ? "—" : String(v);
            return [el("dt", { text: campo }), el("dd", { text: txt })];
          }),
        ),
      ),
    );
  } else {
    const canais = lead.qtd_canais ?? [lead.tem_site && !lead.site_so_rede_social, lead.tem_whatsapp, lead.tem_email, lead.tem_instagram, lead.tem_facebook, lead.tem_linkedin].filter(Boolean).length;
    const btnReanalisar = el("button", { type: "button", class: "btn btn-pri", text: "Reanalisar no modo Normal" });
    btnReanalisar.addEventListener("click", () => iniciarReanaliseNormal());
    partes.push(
      el("div", { class: "det-bloco" }, el("p", { class: "eyebrow", text: "Motivo · Regras" }), el("p", { class: "motivo-texto", text: lead.motivo })),
      el(
        "div",
        { class: "det-bloco" },
        el("p", { class: "eyebrow", text: "Dados da empresa" }),
        el(
          "div",
          { class: "dados-grid4" },
          el("div", { class: "dado-mini" }, el("span", { text: "NOTA" }), el("strong", { text: nota(lead.nota) })),
          el("div", { class: "dado-mini" }, el("span", { text: "AVALIAÇÕES" }), el("strong", { text: numero(lead.avaliacoes) })),
          el("div", { class: "dado-mini" }, el("span", { text: "CANAIS" }), el("strong", { text: numero(canais) })),
          el("div", { class: "dado-mini" }, el("span", { text: "SITE" }), el("strong", { text: lead.tem_site && !lead.site_so_rede_social ? "Sim" : "Não" })),
        ),
      ),
      el(
        "div",
        { class: "cta-ia-card" },
        el("b", { text: "Quer um diagnóstico com IA?" }),
        el("p", { text: "Este lead foi classificado só por regras. No modo Normal, a IA explica o motivo, aponta lacunas e sugere a abordagem." }),
        btnReanalisar,
      ),
    );
  }

  partes.push(
    el("div", { class: "det-f" }, el("span", { class: "kbd", text: "↑↓" }), "navegar ·", el("span", { class: "kbd", text: "W" }), "WhatsApp ·", el("span", { class: "kbd", text: "C" }), "copiar ·", el("span", { class: "kbd", text: "Esc" }), "fechar"),
  );

  painel.replaceChildren(el("div", { class: "det-conteudo" }, ...partes));
  painel.classList.remove("troca");
  if (animarTroca && !movimentoReduzido.matches) {
    void painel.offsetHeight;
    painel.classList.add("troca");
  }
}

function garantirLinhaVisivel(id) {
  const wrap = $("#resultado .tbl-wrap");
  if (!wrap) return;
  const idx = estado.filtrados.findIndex((l) => l.lead_id === id);
  if (idx < 0) return;
  const cabH = $("#resultado thead")?.offsetHeight || 40;
  const topo = idx * ALTURA_LINHA_LEAD;
  const base = topo + ALTURA_LINHA_LEAD;
  if (topo < wrap.scrollTop) {
    wrap.scrollTop = topo;
    renderizarJanelaTabela(true);
  } else if (base > wrap.scrollTop + wrap.clientHeight - cabH) {
    wrap.scrollTop = Math.max(0, base - (wrap.clientHeight - cabH));
    renderizarJanelaTabela(true);
  }
}

function selecionarLead(id) {
  if (id == null) return fecharDetalhe(false);
  const estavaFechado = estado.detFechado;
  estado.detFechado = false;
  estado.selId = id;
  garantirLinhaVisivel(id);
  const selAnt = $("#linhas tr.sel");
  if (selAnt && selAnt.dataset.id !== id) {
    selAnt.classList.remove("sel");
    selAnt.setAttribute("aria-current", "false");
  }
  const nova = $(`#linhas tr[data-id="${CSS.escape(id)}"]`);
  if (nova) {
    nova.classList.add("sel");
    nova.setAttribute("aria-current", "true");
  }
  desenharDetalhe(!estavaFechado);
  atualizarVisibilidadeDetalhe(estavaFechado);
}

$("#det")?.addEventListener("animationend", (e) => {
  if (e.animationName === "det-in") $("#det")?.classList.remove("troca");
});
$("#det")?.addEventListener("click", (e) => {
  if (e.target.closest("#btn-fechar-det")) return fecharDetalhe(true);
  if (e.target.closest("#btn-det-ant")) {
    const idx = estado.filtrados.findIndex((l) => l.lead_id === estado.selId);
    if (idx > 0) selecionarLead(estado.filtrados[idx - 1].lead_id);
    return;
  }
  if (e.target.closest("#btn-det-prox")) {
    const idx = estado.filtrados.findIndex((l) => l.lead_id === estado.selId);
    if (idx >= 0 && idx < estado.filtrados.length - 1) selecionarLead(estado.filtrados[idx + 1].lead_id);
    return;
  }
  const btn = e.target.closest(".det-acc-btn");
  if (btn) alternarSecaoDetalhe(btn.closest(".det-acc"), btn);
});

$("#rank-busca")?.addEventListener("input", (e) => {
  estado.buscaRank = e.target.value;
  desenharRanking();
});
$("#rank-chips-rapidos")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-quick]");
  if (!btn) return;
  const q = btn.dataset.quick;
  if (q === "todos") estado.filtros = filtrosPadrao();
  else if (q === "p1") estado.filtros.prioridade = estado.filtros.prioridade === "p1" ? "todos" : "p1";
  else if (q === "bons") estado.filtros.status = estado.filtros.status === "bons" ? null : "bons";
  else if (q === "div") estado.filtros.prioridade = estado.filtros.prioridade === "div" ? "todos" : "div";
  else if (q === "sem_site") estado.filtros.site = estado.filtros.site === "sem" ? null : "sem";
  estado.rascunhoFiltros = copiarFiltros(estado.filtros);
  desenharRanking();
});
$("#cabecalho")?.addEventListener("click", (e) => {
  if (!e.target.closest('[data-ord="aval"]')) return;
  estado.ordemAval = estado.ordemAval === "padrao" ? "desc" : estado.ordemAval === "desc" ? "asc" : "padrao";
  desenharRanking();
});
$("#linhas")?.addEventListener("click", (e) => {
  if (e.target.closest('[data-acao="limpar-filtros"]')) return limparFiltros();
  const tr = e.target.closest("tr[data-id]");
  if (tr) selecionarLead(tr.dataset.id);
});
$("#btn-filtrar")?.addEventListener("click", () => (estado.filtrosAberto ? fecharFiltros(false) : abrirFiltros()));
$("#filtros-painel")?.addEventListener("click", (e) => e.stopPropagation());
$("#filtros-corpo")?.addEventListener("click", (e) => {
  const chip = e.target.closest("[data-grupo][data-valor]");
  if (!chip) return;
  e.stopPropagation();
  const { grupo, valor } = chip.dataset;
  const r = estado.rascunhoFiltros;
  if (grupo === "prioridade") r.prioridade = valor === "todos" || r.prioridade === valor ? "todos" : valor;
  else if (grupo === "contatos") {
    const i = r.contatos.indexOf(valor);
    if (i >= 0) r.contatos.splice(i, 1);
    else r.contatos.push(valor);
  } else r[grupo] = r[grupo] === valor ? null : valor;
  desenharFiltrosPopover();
});
$("#btn-limpar-filtros")?.addEventListener("click", limparFiltros);
$("#btn-aplicar-filtros")?.addEventListener("click", aplicarFiltros);

$("#btn-detalhes-analise")?.addEventListener("click", () => {
  const a = estado.analiseAtual || {};
  const llm = rankingUsaIa();
  const modoNome = estado.modoDoRanking === "profundo" ? "Profundo (IA + DNS + PageSpeed)" : llm ? "Normal (IA + Web)" : "Rápido (Regras + Camada 1)";
  const linha = (k, v) => [el("dt", { text: k }), el("dd", { text: v })];
  $("#modal-det-corpo").replaceChildren(
    el(
      "dl",
      {},
      ...linha("Arquivo", estado.nomeArquivo || "—"),
      ...linha("Modo", modoNome),
      ...linha("Modelo", llm ? a.modelo || estado.info?.modelo || "—" : "regras em código"),
      ...linha("Prompt", llm ? a.versao_prompt || "v4" : "—"),
      ...(llm && a.persona ? linha("Persona", nomeDaPersona(a.persona)) : []),
      ...linha("Data", dataCurta(a.data) || "—"),
      ...linha("Duração total", formatarDuracao(a.duracao_segundos)),
      ...linha("Média por lead", formatarMediaPorLead(a.duracao_segundos, (estado.ranking || []).length) || "—"),
    ),
    el("div", { class: "aviso info" }, el("b", { text: "AVISO" }), "Use o Vitra como ferramenta auxiliar para apoiar o contato com clientes. Análises por IA podem cometer erros e não substituem a revisão comercial. O Vitra não lê comentários do Google Maps e não entra em contato com nenhum lead."),
  );
  abrirModal("modal-detalhes");
});

function baixarCsvRanking(ranking, nomeArquivo) {
  if (!ranking?.length) return;
  const temBriefing = ranking.some((lead) => lead.tipo_oferta || lead.gancho_abordagem);
  const temProfundo = ranking.some((lead) => lead.tese_venda || lead.abordagens);
  const colunas = ["posicao", "empresa", "categoria", "bairro", "cidade", "nota", "avaliacoes", "bom_lead", "prioridade", "motivo"];
  if (temBriefing) colunas.push("tipo_oferta", "lacunas", "gancho_abordagem");
  if (temProfundo) colunas.push("tese_venda", "melhorias_top3", "abordagem_curta", "abordagem_consultiva", "roteiro_audio_30s");
  const celula = (v) => {
    const t = v == null ? "" : Array.isArray(v) ? v.join(" | ") : String(v);
    return /[;"\n\r]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t;
  };
  const linhas = ranking.map((lead) =>
    colunas
      .map((c) => {
        if (c === "nota") return lead.nota == null ? "" : String(lead.nota).replace(".", ",");
        if (c === "bom_lead") return simNao(lead.bom_lead);
        if (c === "abordagem_curta") return celula(lead.abordagens?.curta ?? lead.gancho_abordagem ?? "");
        if (c === "abordagem_consultiva") return celula(lead.abordagens?.consultiva ?? "");
        if (c === "roteiro_audio_30s") return celula(lead.abordagens?.audio_30s ?? "");
        return celula(lead[c]);
      })
      .join(";"),
  );
  const csv = "\uFEFF" + [colunas.join(";"), ...linhas].join("\r\n");
  const link = el("a", { href: URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" })), download: (nomeArquivo || "leads").replace(/\.csv$/i, "") + "_ranqueado.csv" });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  anunciar("CSV ranqueado baixado.");
}

$("#baixar")?.addEventListener("click", () => baixarCsvRanking(estado.ranking, estado.nomeArquivo));

// Divisória redimensionável em #tela-ranking (agrupada em rAF — 60 fps)
function iniciarDivisorRanking() {
  const shellRank = $("#rank-shell");
  const divisor = shellRank?.querySelector('[data-divisor="det"]');
  if (!shellRank || !divisor) return;
  const salva = Number(lembrado("vitra-rank-det"));
  if (Number.isFinite(salva) && salva >= 300 && salva <= 620) shellRank.style.setProperty("--det-w", `${Math.round(salva)}px`);

  let arrasto = null;
  divisor.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    if (shellRank.getBoundingClientRect().width <= 900) return;
    e.preventDefault();
    const wInicial = $("#det").getBoundingClientRect().width;
    const maxW = Math.min(620, Math.max(300, Math.floor(shellRank.getBoundingClientRect().width - 480)));
    arrasto = { id: e.pointerId, x: e.clientX, w: wInicial, max: maxW, atual: Math.round(wInicial), raf: 0 };
    try {
      divisor.setPointerCapture(e.pointerId);
    } catch {}
    divisor.classList.add("ativo");
    document.body.classList.add("redimensionando");
  });
  divisor.addEventListener("pointermove", (e) => {
    if (!arrasto || e.pointerId !== arrasto.id) return;
    const alvo = Math.round(Math.min(arrasto.max, Math.max(300, arrasto.w - (e.clientX - arrasto.x))));
    if (alvo === arrasto.atual) return;
    arrasto.atual = alvo;
    if (!arrasto.raf) {
      arrasto.raf = requestAnimationFrame(() => {
        if (!arrasto) return;
        arrasto.raf = 0;
        shellRank.style.setProperty("--det-w", `${arrasto.atual}px`);
      });
    }
  });
  const fim = (e) => {
    if (!arrasto || e.pointerId !== arrasto.id) return;
    if (arrasto.raf) cancelAnimationFrame(arrasto.raf);
    const final = arrasto.atual;
    arrasto = null;
    if (divisor.hasPointerCapture(e.pointerId)) divisor.releasePointerCapture(e.pointerId);
    divisor.classList.remove("ativo");
    document.body.classList.remove("redimensionando");
    shellRank.style.setProperty("--det-w", `${final}px`);
    guardar("vitra-rank-det", String(final));
    divisor.setAttribute("aria-valuenow", String(final));
  };
  divisor.addEventListener("pointerup", fim);
  divisor.addEventListener("pointercancel", fim);
  divisor.addEventListener("dblclick", () => {
    shellRank.style.removeProperty("--det-w");
    esquecer("vitra-rank-det");
  });
}

// ---------- 5 a 9. Nova análise · Assistente 4 Etapas ----------

async function carregarUltimaAnaliseNoAtalho() {
  const card = $("#wiz-ultima-card");
  if (!card) return;
  try {
    const lista = await buscarJson("/api/historico");
    estado.historico = lista;
    const ultima = lista[0];
    card.hidden = !ultima;
    if (!ultima) return;
    $("#wiz-ultima-titulo").textContent = `Última análise · ${dataCurta(ultima.data).split(",")[0]}`;
    $("#wiz-ultima-sub").textContent = `${ultima.arquivo} · ${plural(ultima.leads, "lead", "leads")} · ${plural(ultima.bons, "bom lead", "bons leads")}`;
    $("#wiz-abrir-ultima").onclick = () => irPara(`analisados/${encodeURIComponent(ultima.id)}`);
  } catch {
    card.hidden = true;
  }
}

function mostrarErroNova(texto, etapa = estado.etapaWizard) {
  const alvo = etapa === 1 ? $("#aviso-erro-etapa1") : $("#aviso-erro");
  if (!alvo) return;
  alvo.replaceChildren(el("b", { text: "ATENÇÃO" }), " ", texto);
  alvo.hidden = false;
}

function limparErrosNova() {
  for (const id of ["#aviso-erro-etapa1", "#aviso-erro"]) {
    const e = $(id);
    if (e) e.hidden = true;
  }
}

async function carregarArquivoWizard(arquivo, nome) {
  limparErrosNova();
  if (!estado.info) return mostrarErroNova("Não consegui falar com o servidor. Abra a tela pelo arquivo iniciar.bat.", 1);
  const corpo = new FormData();
  corpo.append("arquivo", arquivo, nome);
  try {
    const inspecao = await buscarJson("/api/inspecionar", { method: "POST", body: corpo });
    if (!inspecao.leads_validos) return mostrarErroNova("O CSV não tem nenhum lead válido.", 1);
    estado.arquivo = arquivo;
    estado.nomeArquivo = nome;
    estado.inspecao = inspecao;
    estado.reanaliseId = null;
    estado.etapaWizard = 2;
    estado.pausado = false;
    desenharWizard();
    anunciar(`Arquivo ${nome} carregado, com ${inspecao.leads_validos} leads.`);
  } catch (erro) {
    mostrarErroNova(erro.message, 1);
  }
}

function desenharTrilhoWizard() {
  const info = estado.info || {};
  const etapa = estado.etapaWizard;
  const llm = modoUsaIa();
  const temChave = Boolean(chaveDigitada());
  const linhas = estado.inspecao?.leads_validos || estado.totalClassificando || 0;
  const nomeModo = nomeDoModo();

  const textos = {
    1: estado.arquivo ? `${plural(linhas, "lead", "leads")} · ${etapa === 2 ? "trocar arquivo" : estado.nomeArquivo}` : "nenhum arquivo",
    2: !llm
      ? "Rápido · offline, sem chave"
      : temChave
        ? `${nomeModo} · chave da sessão`
        : info.chave_no_env
          ? `${nomeModo} · chave do arquivo .env`
          : `${nomeModo} · falta a chave`,
    3: estado.ocupado
      ? `${estado.feitos} de ${estado.totalClassificando} leads · ${estado.doCache} do cache`
      : estado.ultimaConcluida
        ? `${estado.ultimaConcluida.ranking.length} leads · ${estado.doCache} do cache`
        : estado.arquivo
          ? "aguardando início"
          : "aguardando o arquivo",
    4: "ranking pronto",
  };

  document.querySelectorAll("#etapas .stp").forEach((li) => {
    const n = Number(li.dataset.etapa);
    const done = n < etapa;
    const on = n === etapa;
    li.classList.toggle("done", done);
    li.classList.toggle("on", on);
    const marcador = li.querySelector(".c");
    if (done) marcador.replaceChildren(iconeSvg("i-check"));
    else marcador.textContent = String(n);
    li.querySelector("small").textContent = textos[n];
    const btn = li.querySelector(".stp-btn");
    btn.disabled = estado.ocupado || (n === 2 && !estado.arquivo) || n === 3 || (n === 4 && !estado.ultimaConcluida);
    if (on) btn.setAttribute("aria-current", "step");
    else btn.removeAttribute("aria-current");
  });
}

function desenharModosWizard() {
  const container = $("#wiz-modos");
  if (!container) return;
  const linhas = estado.inspecao?.leads_validos || 0;
  const modos = modosDisponiveis();

  container.replaceChildren(
    ...modos.map((m) => {
      const ativo = m.id === estado.modo;
      const icId = !m.disponivel ? "i-lock" : m.id === "rapido" ? "i-zap" : "i-sparkles";
      const tagClasse = !m.disponivel ? "modo-tag breve" : m.id === "rapido" ? "modo-tag gratis" : m.id === "profundo" ? "modo-tag profundo" : "modo-tag ia";
      const custo = !m.disponivel ? "—" : m.id === "rapido" ? "R$ 0" : "Grátis";
      const tempo = !m.disponivel ? "—" : estimativaCurta(linhas, m.id);
      const requer = !m.disponivel ? "—" : m.id === "rapido" ? "Nada" : "Chave Groq";

      return el(
        "button",
        {
          type: "button",
          class: `modo-card-wiz${ativo ? " ativo" : ""}${!m.disponivel ? " breve" : ""}`,
          role: "radio",
          "aria-checked": String(ativo),
          "data-modo": m.id,
          disabled: !m.disponivel,
        },
        el(
          "div",
          { class: "mc-topo" },
          el("span", { class: "mc-ic", "aria-hidden": "true" }, iconeSvg(icId)),
          el("span", { class: "mc-radio", "aria-hidden": "true" }, ativo ? iconeSvg("i-check") : null),
        ),
        el("div", { class: "mc-titulo" }, el("b", { text: m.nome }), el("span", { class: tagClasse, text: m.selo })),
        el("p", { class: "mc-desc", text: m.resumo }),
        el(
          "div",
          { class: "mc-meta" },
          el("div", { class: "mc-meta-row" }, el("span", {}, iconeSvg("i-circle-dollar-sign"), "Custo"), el("strong", { text: custo })),
          el("div", { class: "mc-meta-row" }, el("span", {}, iconeSvg("i-clock"), "Tempo"), el("strong", { text: tempo })),
          el("div", { class: "mc-meta-row" }, el("span", {}, iconeSvg("i-key-round"), "Requer"), el("strong", { text: requer })),
        ),
      );
    }),
  );
}

function desenharPersonasWizard() {
  const bloco = $("#persona-bloco");
  const grid = $("#wiz-personas");
  if (!bloco || !grid) return;
  const llm = modoUsaIa();
  bloco.hidden = !llm;
  if (!llm) return;
  const lista = personasDisponiveis();
  grid.replaceChildren(
    ...lista.map((p) => {
      const ativo = p.id === estado.opcoes.persona;
      return el(
        "button",
        { type: "button", class: `persona-btn${ativo ? " ativo" : ""}`, role: "radio", "aria-checked": String(ativo), "data-persona": p.id },
        el("b", { text: p.nome }),
        el("small", { text: p.resumo }),
      );
    }),
  );
}

let animsAvancado = null;

function atualizarPainelAvancado(animar = false) {
  const card = $("#adv-card-dropdown");
  const btn = $("#btn-avancado");
  const painel = $("#painel-avancado");
  const inner = painel?.querySelector(".adv-card-inner");
  if (!btn || !painel) return;

  const abrir = Boolean(estado.avancadoAberto);
  btn.setAttribute("aria-expanded", String(abrir));
  if (card) card.dataset.open = String(abrir);

  if (!animar || !inner || movimentoReduzido.matches || typeof painel.animate !== "function") {
    if (animsAvancado) {
      animsAvancado.forEach((a) => a.cancel());
      animsAvancado = null;
    }
    card?.classList.remove("animando-adv");
    painel.hidden = !abrir;
    return;
  }

  const alturaAtual = painel.hidden ? 0 : painel.getBoundingClientRect().height;
  const opacidadeAtual = painel.hidden ? 0 : Number(getComputedStyle(inner).opacity) || (abrir ? 0 : 1);
  if (animsAvancado) {
    animsAvancado.forEach((a) => a.cancel());
    animsAvancado = null;
  }

  card?.classList.add("animando-adv");
  if (abrir) painel.hidden = false;
  const alturaAlvo = abrir ? inner.offsetHeight : 0;
  const curva = "cubic-bezier(0.22, 1, 0.36, 1)";
  const dur = abrir ? 340 : 240;

  const animAltura = painel.animate([{ height: `${alturaAtual}px` }, { height: `${alturaAlvo}px` }], { duration: dur, easing: curva });
  const animInner = inner.animate(
    abrir
      ? [
          { opacity: opacidadeAtual, transform: "translate3d(0, -18px, 0) scale(0.985)" },
          { opacity: 1, transform: "translate3d(0, 0, 0) scale(1)" },
        ]
      : [
          { opacity: opacidadeAtual, transform: "translate3d(0, 0, 0) scale(1)" },
          { opacity: 0, transform: "translate3d(0, -14px, 0) scale(0.99)" },
        ],
    { duration: abrir ? 320 : 190, easing: curva },
  );
  animsAvancado = [animAltura, animInner];

  animAltura.onfinish = () => {
    if (animsAvancado?.[0] !== animAltura) return;
    animsAvancado = null;
    card?.classList.remove("animando-adv");
    if (!abrir) painel.hidden = true;
  };
}

function desenharEtapa2() {
  const info = estado.info || {};
  const insp = estado.inspecao;
  if (!insp) return;
  const llm = modoUsaIa();
  const temChave = Boolean(chaveDigitada()) || Boolean(info.chave_no_env);
  const cota = estimarCota(insp.leads_validos, estado.modo);

  $("#etapa2-sub").textContent = `Escolha como classificar as ${plural(insp.leads_validos, "empresa", "empresas")} e confira o que será enviado à IA`;
  $("#arq-nome").textContent = estado.nomeArquivo;
  $("#arq-conta").textContent = `${plural(insp.total_linhas, "linha", "linhas")} · ${plural(insp.colunas.length, "coluna", "colunas")} · UTF-8 · ${formatarBytes(insp.tamanho_bytes || 0)}`;

  desenharModosWizard();
  desenharPersonasWizard();

  const faixa = $("#chave-faixa");
  const txt = $("#chave-faixa-txt");
  const ic = $("#chave-faixa-ic use");
  if (!llm) {
    faixa.className = "chave-faixa neutro";
    txt.textContent = "Modo Rápido não precisa de chave";
    ic.setAttribute("href", `${ICONES_URL}#i-zap`);
  } else if (chaveDigitada()) {
    faixa.className = "chave-faixa";
    txt.textContent = "Chave informada para esta sessão";
    ic.setAttribute("href", `${ICONES_URL}#i-check`);
  } else if (info.chave_no_env) {
    faixa.className = "chave-faixa";
    txt.textContent = "Chave do arquivo .env detectada";
    ic.setAttribute("href", `${ICONES_URL}#i-check`);
  } else {
    faixa.className = "chave-faixa alerta";
    txt.textContent = "Nenhuma chave Groq configurada";
    ic.setAttribute("href", `${ICONES_URL}#i-alert-triangle`);
  }
  $("#btn-alterar-chave").hidden = !llm;

  if (!animsAvancado) atualizarPainelAvancado(false);
  const tagsAdv = [
    `prompt ${estado.opcoes.versao_prompt}`,
    estado.opcoes.usar_prefiltro_regras ? "pré-filtro" : null,
    estado.opcoes.usar_html ? "HTML" : null,
    estado.opcoes.usar_pagespeed ? "PageSpeed" : null,
    `cache ${estado.opcoes.usar_cache ? "on" : "off"}`,
  ].filter(Boolean);
  $("#avancado-resumo").textContent = `Avançado · ${tagsAdv.join(" · ")}`;
  $("#adv-ps-info").textContent = `Só leads com site próprio (${numero(insp.com_site)} com site · ${numero(insp.sem_site)} de fora).`;
  const psChaveInput = $("#adv-ps-chave");
  if (psChaveInput) {
    psChaveInput.placeholder = info.chave_pagespeed_no_env
      ? "Chave PAGESPEED_API_KEY detectada no .env (opcional sobrescrever)"
      : "Opcional: cole uma chave Google PageSpeed para cota maior";
  }

  const avisoCota = $("#aviso-cota-limite");
  if (avisoCota) {
    avisoCota.hidden = !cota.alerta;
    if (cota.alerta) {
      avisoCota.className = `aviso ${cota.bloqueado ? "atencao" : "cuidado"}`;
      const tituloCota = cota.bloqueado ? "LIMITE DO MODO NORMAL" : estado.modo === "profundo" ? "TRIAGEM TOP 60" : "ESTIMATIVA DE COTA";
      avisoCota.replaceChildren(el("b", { text: tituloCota }), " ", cota.alerta);
    }
  }

  const avisoSemChave = $("#aviso-sem-chave");
  avisoSemChave.hidden = !llm || temChave;
  if (!avisoSemChave.hidden) {
    avisoSemChave.replaceChildren(
      el("b", { text: "CHAVE PRÓPRIA" }),
      " Para classificar no modo Normal (IA), clique em Alterar acima para colar sua chave gratuita do Groq (ou troque para o modo Rápido).",
    );
  }

  const tempoInfo = estimativaTempoDetalhada(insp.leads_validos, estado.modo);
  $("#res-leads").textContent = numero(insp.leads_validos);
  $("#res-cota").textContent = cota.texto;
  if ($("#res-cota-sub")) $("#res-cota-sub").textContent = cota.sub || "";
  $("#res-custo").textContent = llm ? "Grátis" : "R$ 0";
  $("#res-tempo").textContent = tempoInfo.resumo;
  if ($("#res-tempo-sub")) $("#res-tempo-sub").textContent = tempoInfo.sub || "";

  const btn = $("#classificar");
  btn.disabled = estado.ocupado || (llm && (!temChave || cota.bloqueado));
  $("#classificar-txt").textContent = `Classificar ${plural(insp.leads_validos, "lead", "leads")}`;

  // Coluna direita: O que a IA recebe + avisos nos dados
  const campos = info.campos_para_llm || [];
  $("#wiz-campos-qtd").textContent = numero(campos.length);
  $("#wiz-campos-ia").replaceChildren(...campos.map((c) => el("span", { text: c })));

  const boxAvisos = $("#wiz-avisos-dados");
  if (insp.avisos?.length) {
    boxAvisos.hidden = false;
    boxAvisos.replaceChildren(
      el("p", { class: "aviso-titulo" }, iconeSvg("i-alert-triangle"), plural(insp.avisos.length, "aviso nos dados", "avisos nos dados")),
      ...insp.avisos.map((a) => el("p", { text: a })),
    );
  } else {
    boxAvisos.hidden = true;
  }

  const boxEx = $("#aviso-exemplo-arq");
  const ehEx = estado.nomeArquivo === "leads_ficticios.csv";
  boxEx.hidden = !ehEx;
  if (ehEx) boxEx.replaceChildren(el("b", { text: "DADOS DE TESTE" }), " Estas 30 empresas não são reais. Foram criadas apenas para testar o Vitra.");
}

function desenharEtapa3() {
  const total = Math.max(1, estado.totalClassificando || 1);
  const pct = porcento(estado.feitos, total);
  const econ = (estado.economizadosRegras || 0) + (estado.economizadosSaturado || 0) + (estado.economizadosTriagem || 0);
  const novos = Math.max(0, estado.feitos - estado.doCache - econ);
  const decorridoMs = tempoDecorridoMs();
  const decorridoMin = decorridoMs / 60000;
  const vel = decorridoMin > 0.05 && estado.feitos > 0 ? Math.max(1, Math.round(estado.feitos / decorridoMin)) : null;
  const faltam = vel && estado.feitos < total ? Math.max(1, Math.ceil((total - estado.feitos) / vel)) : null;

  if ($("#prog-tempo-val")) $("#prog-tempo-val").textContent = formatarCronometro(decorridoMs);

  const textosFase = {
    prefiltro: "Aplicando pré-filtro pelas 5 regras (0 tokens gastos)…",
    triagem_top60: "Aplicando triagem automática Top 60 pelo score da Camada 1…",
    saturado: "Pulando leads com site já maduro (0 tokens gastos)…",
    classificando_profundo: "Executando dossiê Profundo (DNS, PageSpeed e 3 abordagens)…",
    classificando_lote: "Analisando sites e classificando em lotes otimizados…",
    classificando: "Classificando leads na IA…",
  };
  const faseEl = $("#prog-fase");
  if (faseEl) faseEl.textContent = textosFase[estado.faseAtual] || "Leads já classificados ficam no cache se você pausar ou cancelar";

  $("#prog-feitos").textContent = numero(estado.feitos);
  $("#prog-total-txt").textContent = `de ${plural(total, "lead", "leads")}`;
  $("#prog-pct").textContent = `${pct}%`;
  $("#prog").max = total;
  $("#prog").value = estado.feitos;
  $("#prog-cache").textContent = numero(estado.doCache);
  if ($("#prog-econ")) $("#prog-econ").textContent = numero(econ);
  $("#prog-novos").textContent = numero(novos);
  $("#prog-vel").textContent = vel ? `~${vel} leads/min` : "calculando…";
  $("#prog-faltam").textContent = faltam ? `~${faltam} min` : estado.feitos >= total ? "pronto" : "—";

  const btnPausar = $("#pausar-classificacao");
  btnPausar.querySelector("use").setAttribute("href", `${ICONES_URL}#${estado.pausado ? "i-play" : "i-pause"}`);
  btnPausar.querySelector("span").textContent = estado.pausado ? "Retomar" : "Pausar";

  const ul = $("#ultimos-classificados");
  if (!estado.ultimosLive.length) {
    ul.replaceChildren(el("li", { class: "nota", text: "Aguardando o primeiro veredito…" }));
  } else {
    ul.replaceChildren(
      ...estado.ultimosLive.slice(0, 6).map((l) =>
        el(
          "li",
          { class: "ultimo-item" },
          el("div", { class: "ultimo-esq" }, el("b", { text: l.empresa }), el("small", { text: `${l.categoria} · ${l.bairro}` })),
          el(
            "div",
            { class: "ultimo-dir" },
            el("span", { class: "ultimo-nota", text: `nota ${nota(l.nota)}` }),
            l.bom_lead ? el("span", { class: `prio p${l.prioridade}`, text: `Prioridade ${l.prioridade}` }) : el("span", { class: "badge b-nao", text: "Descartar" }),
          ),
        ),
      ),
    );
  }

  const p = estado.parcial;
  const baseParcial = Math.max(1, estado.feitos);
  const barraP = (rotulo, n, classe) =>
    el(
      "div",
      { class: "parcial-row" },
      el("div", { class: "parcial-topo" }, el("span", { text: rotulo }), el("strong", { text: numero(n) })),
      el("div", { class: "barra-trilho" }, el("span", { class: `barra-v bar-${classe}`, style: `--parte:${porcento(n, baseParcial)}%` })),
    );
  $("#parcial-barras").replaceChildren(
    barraP("Prioridade 1", p.p1, "p1"),
    barraP("Prioridade 2", p.p2, "p2"),
    barraP("Prioridade 3", p.p3, "p3"),
    barraP("Descartar", p.desc, "nao"),
  );
}

function desenharEtapa4() {
  const c = estado.ultimaConcluida;
  if (!c) return;
  const leads = c.ranking || [];
  const llm = rankingUsaIa(c.classificador);
  const bons = leads.filter((l) => l.bom_lead).length;
  const p1 = leads.filter((l) => l.bom_lead && l.prioridade === 1).length;
  const divs = llm ? leads.filter(diverge).length : 0;
  const { enviados, cache, economizados } = contarUsoIaRanking(leads, llm);
  const mediaLead = formatarMediaPorLead(c.duracao_segundos, leads.length);

  $("#concl-sub").textContent = `${c.historico_id ? "Salva em Analisados" : "Pronta para revisão"} · ${dataCurta(c.data)}${llm ? ` · prompt ${c.versao_prompt}` : " · modo Rápido"}`;
  $("#concl-titulo").textContent = `${plural(leads.length, "lead classificado", "leads classificados")} em ${formatarDuracao(c.duracao_segundos)}`;
  $("#concl-subtitulo").textContent = `${plural(bons, "bom lead", "bons leads")} (${porcento(bons, leads.length)}%)${mediaLead ? ` · média de ${mediaLead}` : ""}`;

  const kpi = (k, v, sub) => el("div", { class: "concl-kpi" }, el("span", { text: k }), el("strong", { text: v }), el("small", { text: sub }));
  const subApiConcl = !llm
    ? "modo regras, sem custo"
    : economizados > 0
      ? `${numero(economizados)} economizados · ${numero(cache)} do cache`
      : `de ${numero(estado.info?.pedidos_por_dia || 1000)}/dia · ${numero(cache)} do cache`;
  $("#concl-kpis").replaceChildren(
    kpi("BONS LEADS", numero(bons), `${porcento(bons, leads.length)}% do arquivo`),
    kpi("PRIORIDADE 1", numero(p1), "vale contatar primeiro"),
    kpi("DIVERGÊNCIAS", llm ? numero(divs) : "—", llm ? "IA discorda das regras" : "só nos modos com IA"),
    kpi("LEADS NA IA", numero(enviados), subApiConcl),
  );

  $("#btn-ver-todos-concl").textContent = `Ver todos os ${numero(leads.length)}`;
  $("#concl-top3").replaceChildren(
    ...leads.slice(0, 3).map((l) =>
      el(
        "li",
        { class: "top3-item" },
        l.bom_lead ? el("span", { class: `prio p${l.prioridade}`, text: `Prioridade ${l.prioridade}` }) : el("span", { class: "badge b-nao", text: "Descartar" }),
        el("div", { class: "top3-nm" }, el("b", { text: l.empresa }), el("small", { text: `${l.categoria} · ${l.bairro}` })),
        el("span", { class: "top3-oferta", text: llm && l.bom_lead ? OFERTA_META[l.tipo_oferta] || "" : "" }),
        el("span", { class: "top3-nota", text: `nota ${nota(l.nota)} · ${numero(l.avaliacoes)} aval.` }),
      ),
    ),
  );
}

function desenharWizard() {
  desenharTrilhoWizard();
  for (let n = 1; n <= 4; n++) {
    const elEtapa = $(`#wiz-etapa-${n}`);
    if (elEtapa) elEtapa.hidden = estado.etapaWizard !== n;
  }
  if (estado.etapaWizard === 2) desenharEtapa2();
  if (estado.etapaWizard === 3) desenharEtapa3();
  if (estado.etapaWizard === 4) desenharEtapa4();
}

// ---------- Execução da classificação (stream JSON Lines) ----------

function tratarEventoStream(evento, motor, versaoUsada, arquivoNome) {
  estado.ultimoEvento = Date.now();
  $("#aviso-espera").hidden = true;
  if (evento.erro) {
    estado.etapaWizard = estado.arquivo ? 2 : 1;
    desenharWizard();
    return mostrarErroNova(evento.erro, estado.etapaWizard);
  }
  if (evento.ranking) {
    estado.feitos = evento.ranking.length;
    estado.doCache = evento.ranking.filter((l) => l.do_cache).length;
    estado.ultimaConcluida = {
      id: evento.historico_id || "local",
      historico_id: evento.historico_id,
      ranking: evento.ranking,
      duracao_segundos: evento.duracao_segundos,
      arquivo: arquivoNome,
      classificador: motor,
      modelo: rankingUsaIa(motor) ? estado.info?.modelo : null,
      versao_prompt: rankingUsaIa(motor) ? versaoUsada : null,
      data: new Date().toISOString(),
    };
    estado.etapaWizard = 4;
    desenharWizard();
    return anunciar(`Análise concluída com ${evento.ranking.length} leads.`);
  }
  estado.feitos = evento.feitos;
  estado.totalClassificando = evento.total;
  if (evento.do_cache) estado.doCache += 1;
  if (evento.economizados_regras != null) estado.economizadosRegras = evento.economizados_regras;
  if (evento.economizados_saturado != null) estado.economizadosSaturado = evento.economizados_saturado;
  if (evento.economizados_triagem != null) estado.economizadosTriagem = evento.economizados_triagem;
  if (evento.fase) estado.faseAtual = evento.fase;
  if (evento.lead_atual) {
    estado.ultimosLive.unshift(evento.lead_atual);
    if (!evento.lead_atual.bom_lead) estado.parcial.desc += 1;
    else if (evento.lead_atual.prioridade === 1) estado.parcial.p1 += 1;
    else if (evento.lead_atual.prioridade === 2) estado.parcial.p2 += 1;
    else estado.parcial.p3 += 1;
  }
  desenharTrilhoWizard();
  desenharEtapa3();
}

async function executarStreamClassificacao(url, corpo, motor, versaoUsada, arquivoNome, totalPrevisto) {
  const retomando = estado.pausado;
  estado.ocupado = true;
  estado.pausado = false;
  estado.feitos = 0;
  estado.totalClassificando = totalPrevisto;
  estado.doCache = 0;
  estado.economizadosRegras = 0;
  estado.economizadosSaturado = 0;
  estado.economizadosTriagem = 0;
  estado.faseAtual = "";
  estado.ultimosLive = [];
  estado.parcial = { p1: 0, p2: 0, p3: 0, desc: 0 };
  if (!retomando) estado.tempoAcumuladoMs = 0;
  estado.inicioClassificacao = Date.now();
  estado.ultimoEvento = Date.now();
  estado.etapaWizard = 3;
  limparErrosNova();
  $("#aviso-espera").hidden = true;
  desenharWizard();
  anunciar("Classificação iniciada.");

  let cancelada = false;
  estado.abortador = new AbortController();
  try {
    const resposta = await fetch(url, { method: "POST", body: corpo, signal: estado.abortador.signal });
    if (!resposta.ok) {
      const detalhe = (await resposta.json().catch(() => null))?.detail;
      estado.etapaWizard = estado.arquivo ? 2 : 1;
      desenharWizard();
      mostrarErroNova(typeof detalhe === "string" ? detalhe : `O servidor recusou o pedido (erro ${resposta.status}).`, estado.etapaWizard);
    } else {
      const leitor = resposta.body.getReader();
      const decod = new TextDecoder();
      let resto = "";
      for (;;) {
        const { value, done } = await leitor.read();
        if (done) break;
        resto += decod.decode(value, { stream: true });
        const partes = resto.split("\n");
        resto = partes.pop();
        partes.filter((p) => p.trim()).forEach((p) => tratarEventoStream(JSON.parse(p), motor, versaoUsada, arquivoNome));
      }
      if (resto.trim()) tratarEventoStream(JSON.parse(resto), motor, versaoUsada, arquivoNome);
    }
  } catch (erro) {
    if (erro?.name === "AbortError") {
      cancelada = true;
    } else {
      estado.etapaWizard = estado.arquivo ? 2 : 1;
      desenharWizard();
      mostrarErroNova("A conexão com o servidor caiu. Os leads já classificados ficaram no cache. Classifique de novo.", estado.etapaWizard);
    }
  }
  estado.abortador = null;
  if (cancelada && estado.pausado && estado.inicioClassificacao) {
    estado.tempoAcumuladoMs += Date.now() - estado.inicioClassificacao;
  } else {
    estado.tempoAcumuladoMs = 0;
  }
  estado.ocupado = false;
  if (cancelada && estado.pausado) {
    $("#aviso-espera").replaceChildren(el("b", { text: "PAUSADO" }), " Os leads já processados ficaram no cache. Clique em Retomar para continuar de onde parou.");
    $("#aviso-espera").hidden = false;
    desenharEtapa3();
    desenharTrilhoWizard();
    anunciar("Classificação pausada.");
  } else if (cancelada) {
    estado.etapaWizard = estado.arquivo ? 2 : 1;
    desenharWizard();
    anunciar("Classificação cancelada.");
  }
}

function anexarOpcoesNoForm(corpo) {
  const op = estado.opcoes;
  corpo.append("versao_prompt", op.versao_prompt);
  corpo.append("temperatura", String(op.temperatura));
  corpo.append("usar_cache", String(op.usar_cache));
  corpo.append("persona", op.persona);
  corpo.append("usar_prefiltro_regras", String(op.usar_prefiltro_regras));
  corpo.append("usar_short_circuit_saturado", String(op.usar_short_circuit_saturado));
  corpo.append("usar_html", String(op.usar_html));
  corpo.append("usar_pagespeed", String(op.usar_pagespeed));
  corpo.append("usar_dns", String(op.usar_dns));
  corpo.append("usar_saude_links", String(op.usar_saude_links));
  corpo.append("dispositivo_pagespeed", op.dispositivo_pagespeed);
  corpo.append("categorias_pagespeed", op.categorias_pagespeed.join(","));
  corpo.append("tamanho_lote", String(op.tamanho_lote));
  const chavePs = chavePagespeedDigitada();
  if (op.usar_pagespeed && chavePs) corpo.append("chave_pagespeed", chavePs);
}

async function classificar() {
  if (estado.ocupado) return;
  if (estado.reanaliseId) return iniciarReanaliseNormal(estado.reanaliseId);
  if (!estado.arquivo) return;
  const motor = classificadorDoModo();
  const corpo = new FormData();
  corpo.append("arquivo", estado.arquivo, estado.nomeArquivo);
  corpo.append("classificador", Array.isArray(estado.info?.modos) && estado.info.modos.length ? estado.modo : motor);
  anexarOpcoesNoForm(corpo);
  const chave = chaveDigitada();
  if (rankingUsaIa(motor) && chave) corpo.append("chave", chave);
  await executarStreamClassificacao("/classificar", corpo, motor, estado.opcoes.versao_prompt, estado.nomeArquivo, estado.inspecao?.leads_validos || 1);
}

async function iniciarReanaliseNormal(idOverride = null) {
  const id = idOverride || estado.analiseId;
  if (!id || id === "local") return irPara("nova");
  estado.reanaliseId = id;
  estado.modo = "normal";
  const nome = estado.nomeArquivo || "leads.csv";
  const total = estado.ranking?.length || 1;
  irPara("nova");
  const corpo = new FormData();
  anexarOpcoesNoForm(corpo);
  const chave = chaveDigitada();
  if (chave) corpo.append("chave", chave);
  await executarStreamClassificacao(`/api/historico/${encodeURIComponent(id)}/reanalisar-normal`, corpo, "llm", estado.opcoes.versao_prompt, nome, total);
}

setInterval(() => {
  if (!estado.ocupado) return;
  if ($("#prog-tempo-val")) $("#prog-tempo-val").textContent = formatarCronometro(tempoDecorridoMs());
  const parado = Math.round((Date.now() - estado.ultimoEvento) / 1000);
  if (parado < 6) return;
  $("#aviso-espera").replaceChildren(
    el("b", { text: "CUIDADO" }),
    " ",
    `Sem resposta há ${parado} s. A API deve estar pedindo espera pelo limite por minuto. O que já foi classificado está no cache.`,
  );
  $("#aviso-espera").hidden = false;
}, 1000);

// Eventos do Wizard
$("#arquivo")?.addEventListener("change", (e) => {
  const f = e.target.files[0];
  if (f) carregarArquivoWizard(f, f.name);
  e.target.value = "";
});

const dropArea = $("#drop");
dropArea?.addEventListener("click", (e) => {
  if (e.target.closest("label[for=arquivo]")) return;
  $("#arquivo")?.click();
});
dropArea?.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    $("#arquivo")?.click();
  }
});
dropArea?.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropArea.classList.add("sobre");
});
dropArea?.addEventListener("dragleave", () => dropArea.classList.remove("sobre"));
dropArea?.addEventListener("drop", (e) => {
  e.preventDefault();
  dropArea.classList.remove("sobre");
  const f = e.dataTransfer.files[0];
  if (f) carregarArquivoWizard(f, f.name);
});

$("#exemplo")?.addEventListener("click", async () => {
  try {
    const resp = await fetch("/api/exemplo");
    if (!resp.ok) throw new Error("erro");
    await carregarArquivoWizard(await resp.blob(), "leads_ficticios.csv");
  } catch {
    mostrarErroNova("Não consegui carregar os dados de exemplo.", 1);
  }
});

$("#etapas")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-ir-etapa]");
  if (!btn || btn.disabled) return;
  estado.etapaWizard = Number(btn.dataset.irEtapa);
  desenharWizard();
});

$("#wiz-modos")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-modo]");
  if (btn && !btn.disabled) definirModo(btn.dataset.modo);
});
$("#wiz-personas")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-persona]");
  if (!btn) return;
  estado.opcoes.persona = btn.dataset.persona;
  desenharEtapa2();
  anunciar(`Persona ${nomeDaPersona(estado.opcoes.persona)} selecionada.`);
});

$("#btn-alterar-chave")?.addEventListener("click", () => {
  const box = $("#chave-inline-box");
  box.hidden = !box.hidden;
  if (!box.hidden) $("#chave-nova")?.focus();
});
$("#btn-fechar-chave")?.addEventListener("click", () => ($("#chave-inline-box").hidden = true));
$("#chave-nova")?.addEventListener("input", (e) => {
  sincronizarInputsChave(e.target.value, e.target);
  desenharEtapa2();
  desenharTrilhoWizard();
});

$("#btn-avancado")?.addEventListener("click", () => {
  estado.avancadoAberto = !estado.avancadoAberto;
  atualizarPainelAvancado(true);
});
$("#adv-prompt")?.addEventListener("change", (e) => {
  estado.opcoes.versao_prompt = e.target.value;
  desenharEtapa2();
});
$("#adv-temp")?.addEventListener("input", (e) => {
  estado.opcoes.temperatura = Number(e.target.value);
  $("#adv-temp-val").textContent = String(estado.opcoes.temperatura);
  $("#adv-temp-nota").textContent = estado.opcoes.temperatura === 0 ? "respostas mais consistentes" : estado.opcoes.temperatura <= 0.4 ? "equilibrado" : "mais variação no texto";
  desenharEtapa2();
});
$("#adv-cache")?.addEventListener("change", (e) => {
  estado.opcoes.usar_cache = e.target.checked;
  desenharEtapa2();
});
$("#adv-prefiltro")?.addEventListener("change", (e) => {
  estado.opcoes.usar_prefiltro_regras = e.target.checked;
  desenharEtapa2();
});
$("#adv-saturado")?.addEventListener("change", (e) => {
  estado.opcoes.usar_short_circuit_saturado = e.target.checked;
  desenharEtapa2();
});
$("#adv-html")?.addEventListener("change", (e) => {
  estado.opcoes.usar_html = e.target.checked;
  desenharEtapa2();
});
$("#adv-pagespeed")?.addEventListener("change", (e) => {
  estado.opcoes.usar_pagespeed = e.target.checked;
  desenharEtapa2();
});
$("#adv-dns")?.addEventListener("change", (e) => {
  estado.opcoes.usar_dns = e.target.checked;
  desenharEtapa2();
});
$("#adv-links")?.addEventListener("change", (e) => {
  estado.opcoes.usar_saude_links = e.target.checked;
  desenharEtapa2();
});
$("#adv-ps-disp")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-disp]");
  if (!btn) return;
  estado.opcoes.dispositivo_pagespeed = btn.dataset.disp;
  preencherControlesAvancado();
  desenharEtapa2();
});
$("#adv-ps-cats")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-cat]");
  if (!btn) return;
  const cat = btn.dataset.cat;
  const atual = new Set(estado.opcoes.categorias_pagespeed);
  if (atual.has(cat) && atual.size > 1) atual.delete(cat);
  else atual.add(cat);
  estado.opcoes.categorias_pagespeed = [...atual];
  preencherControlesAvancado();
  desenharEtapa2();
});
$("#btn-limpar-cache")?.addEventListener("click", async () => {
  if (!estado.arquivo) return;
  const msg = $("#adv-cache-msg");
  const corpo = new FormData();
  corpo.append("arquivo", estado.arquivo, estado.nomeArquivo);
  corpo.append("versao_prompt", estado.opcoes.versao_prompt);
  corpo.append("temperatura", String(estado.opcoes.temperatura));
  corpo.append("persona", estado.opcoes.persona);
  try {
    const res = await buscarJson("/api/cache/limpar", { method: "POST", body: corpo });
    msg.textContent = res.removidos ? `${plural(res.removidos, "entrada removida", "entradas removidas")} do cache.` : "Nenhum lead deste arquivo estava no cache.";
    msg.hidden = false;
  } catch (erro) {
    msg.textContent = erro.message;
    msg.hidden = false;
  }
});
$("#btn-restaurar-avancado")?.addEventListener("click", () => {
  const ehProfundo = estado.modo === "profundo";
  estado.opcoes = {
    versao_prompt: ehProfundo ? "v6" : (estado.info?.prompts_disponiveis || []).includes("v5") ? "v5" : estado.info?.versao_prompt || "v4",
    temperatura: 0,
    usar_cache: true,
    persona: "sites_lp",
    usar_prefiltro_regras: true,
    usar_short_circuit_saturado: true,
    usar_html: true,
    usar_pagespeed: ehProfundo,
    usar_dns: true,
    usar_saude_links: true,
    dispositivo_pagespeed: "mobile",
    categorias_pagespeed: ["performance", "seo"],
    tamanho_lote: ehProfundo ? 3 : 5,
  };
  if ($("#adv-ps-chave")) $("#adv-ps-chave").value = "";
  preencherControlesAvancado();
  $("#adv-cache-msg").hidden = true;
  desenharEtapa2();
});

$("#classificar")?.addEventListener("click", classificar);
$("#pausar-classificacao")?.addEventListener("click", () => {
  if (estado.ocupado) {
    estado.pausado = true;
    estado.abortador?.abort();
  } else if (estado.pausado) {
    classificar();
  }
});
$("#cancelar-classificacao")?.addEventListener("click", () => {
  estado.pausado = false;
  if (estado.ocupado) estado.abortador?.abort();
  else {
    estado.etapaWizard = estado.arquivo ? 2 : 1;
    desenharWizard();
  }
});

function abrirRankingDaConclusao() {
  const c = estado.ultimaConcluida;
  if (!c) return;
  if (c.historico_id) irPara(`analisados/${encodeURIComponent(c.historico_id)}`);
  else irPara("analisados/local");
}
$("#btn-abrir-ranking")?.addEventListener("click", abrirRankingDaConclusao);
$("#btn-ver-todos-concl")?.addEventListener("click", abrirRankingDaConclusao);
$("#btn-baixar-concl")?.addEventListener("click", () => baixarCsvRanking(estado.ultimaConcluida?.ranking, estado.ultimaConcluida?.arquivo));
$("#btn-analisar-outro")?.addEventListener("click", () => {
  estado.arquivo = null;
  estado.nomeArquivo = "";
  estado.inspecao = null;
  estado.ultimaConcluida = null;
  estado.reanaliseId = null;
  estado.etapaWizard = 1;
  desenharWizard();
});

// ---------- Configuração & sincronia global de modos ----------

function definirModo(novoModo) {
  const item = modosDisponiveis().find((m) => m.id === novoModo);
  if (!item || !item.disponivel) return;
  estado.modo = novoModo;
  if (novoModo === "profundo") {
    estado.opcoes.versao_prompt = "v6";
    estado.opcoes.usar_pagespeed = true;
    estado.opcoes.tamanho_lote = 3;
  } else if (novoModo === "normal" && estado.opcoes.versao_prompt === "v6") {
    estado.opcoes.versao_prompt = "v5";
    estado.opcoes.tamanho_lote = 5;
  }
  preencherControlesAvancado();
  desenharConfig();
  if (estado.tela === "nova") desenharWizard();
  anunciar(`Modo ${item.nome} selecionado.`);
}

function desenharConfig() {
  const info = estado.info;
  if (!info) return;
  const llm = modoUsaIa();
  $("#nav-modo").textContent = `v${info.versao} · ${nomeDoModo()}`;
  $("#bloco-chave").hidden = !llm;
  $("#aviso-limites").hidden = !llm;

  $("#modo-cards").replaceChildren(
    ...modosDisponiveis().map((m) => {
      const ativo = m.id === estado.modo;
      const ic = !m.disponivel ? "i-lock" : ativo ? "i-check" : m.id === "rapido" ? "i-zap" : "i-sparkles";
      const tagCl = !m.disponivel ? "modo-tag breve" : m.id === "rapido" ? "modo-tag gratis" : m.id === "profundo" ? "modo-tag profundo" : "modo-tag ia";
      return el(
        "button",
        { type: "button", class: `modo-card${ativo ? " ativo" : ""}${!m.disponivel ? " breve" : ""}`, role: "radio", "aria-checked": String(ativo), "data-modo": m.id, disabled: !m.disponivel },
        iconeSvg(ic, "ic modo-opt-ic"),
        el("span", { class: "modo-opt-corpo" }, el("span", { class: "modo-opt-topo" }, el("b", { text: m.nome }), el("span", { class: tagCl, text: m.selo })), el("span", { class: "modo-opt-desc", text: m.resumo })),
      );
    }),
  );

  $("#nota-modo").textContent =
    estado.modo === "profundo"
      ? `No modo Profundo, o Vitra seleciona os Top 60 leads, consulta HTML, PageSpeed (com print mobile) e DNS MX/NS, e gera tese, 3 abordagens (incl. áudio 30s) e Mini-Auditoria.`
      : llm
        ? `No modo Normal, a IA (${info.modelo}) aplica lotes otimizados (prompt ${estado.opcoes.versao_prompt}) com Raio-X HTML e PageSpeed opcional.`
        : "No modo Rápido, as regras, o benchmarking local e o detector de redes rodam 100% offline, sem chave, sem custo e para 1.000+ leads.";
  $("#nota-chave").textContent = info.chave_no_env
    ? "Há uma chave no arquivo .env da sua máquina. Este campo é opcional. O servidor não salva a chave."
    : "Cole a sua chave gratuita do Groq. Ela vale só para esta sessão. O servidor não salva a chave.";
  $("#aviso-limites").replaceChildren(
    el("b", { text: "CUIDADO" }),
    " ",
    `A chave gratuita aceita ${numero(info.pedidos_por_dia)} pedidos por dia e ${numero(info.tokens_por_minuto)} tokens por minuto. Cerca de 90 a 100 leads novos levam de 12 a 14 minutos. Leads já classificados vêm do cache. O modo Rápido não tem limite.`,
  );

  const linha = (k, v) => [el("dt", { text: k }), el("dd", { text: v })];
  $("#sistema").replaceChildren(
    ...linha("versão", `v${info.versao}`),
    ...linha("modelo", info.modelo),
    ...linha("prompt", info.versao_prompt),
    ...linha("chave no .env", simNao(info.chave_no_env)),
    ...linha("campos enviados", numero(info.campos_para_llm.length)),
  );
  $("#campos").replaceChildren(...info.campos_para_llm.map((c) => el("span", { text: c })));
}

function preencherControlesAvancado() {
  const info = estado.info || {};
  $("#adv-modelo").replaceChildren(el("option", { value: info.modelo || "", text: info.modelo || "openai/gpt-oss-120b" }));
  const prompts = info.prompts_disponiveis || ["v6", "v5", "v4", "v3", "v2"];
  const rotuloPrompt = (p) =>
    p === "v6" ? "v6 · profundo (lote 3)" : p === "v5" ? "v5 · lote otimizado" : p === (info.versao_prompt || "v4") ? `${p} · unitário` : p;
  $("#adv-prompt").replaceChildren(
    ...prompts.map((p) => el("option", { value: p, text: rotuloPrompt(p), selected: p === estado.opcoes.versao_prompt })),
  );
  $("#adv-temp").value = String(estado.opcoes.temperatura);
  $("#adv-temp-val").textContent = String(estado.opcoes.temperatura);
  $("#adv-cache").checked = estado.opcoes.usar_cache;
  if ($("#adv-prefiltro")) $("#adv-prefiltro").checked = estado.opcoes.usar_prefiltro_regras;
  if ($("#adv-saturado")) $("#adv-saturado").checked = estado.opcoes.usar_short_circuit_saturado;
  if ($("#adv-html")) $("#adv-html").checked = estado.opcoes.usar_html;
  if ($("#adv-pagespeed")) $("#adv-pagespeed").checked = estado.opcoes.usar_pagespeed;
  if ($("#adv-dns")) $("#adv-dns").checked = estado.opcoes.usar_dns;
  if ($("#adv-links")) $("#adv-links").checked = estado.opcoes.usar_saude_links;
  document.querySelectorAll("#adv-ps-disp [data-disp]").forEach((b) => {
    const ativo = b.dataset.disp === estado.opcoes.dispositivo_pagespeed;
    b.classList.toggle("ativo", ativo);
    b.setAttribute("aria-pressed", String(ativo));
  });
  document.querySelectorAll("#adv-ps-cats [data-cat]").forEach((b) => {
    const ativo = estado.opcoes.categorias_pagespeed.includes(b.dataset.cat);
    b.classList.toggle("ativo", ativo);
    b.setAttribute("aria-pressed", String(ativo));
  });
}

$("#modo-cards")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-modo]");
  if (btn && !btn.disabled) definirModo(btn.dataset.modo);
});
$("#chave")?.addEventListener("input", (e) => {
  sincronizarInputsChave(e.target.value, e.target);
  if (estado.tela === "nova") desenharWizard();
});

// ---------- Eventos globais (clique fora + teclado) ----------

document.addEventListener("click", (evento) => {
  if (evento.target.closest('[data-fechar-aviso="ia"]')) return dispensarAvisoIa();
  if (estado.filtrosAberto && !evento.target.closest("#filtro-wrap")) fecharFiltros(false);
  if (estado.filtroDataAberto && !evento.target.closest("#hist-filtro-wrap")) fecharFiltroData(false);
});

document.addEventListener("keydown", (evento) => {
  if (evento.key === "Escape") {
    for (const id of ["modal-comparar", "modal-detalhes"]) {
      if (!$(`#${id}`).hidden) {
        evento.preventDefault();
        return fecharModal(id);
      }
    }
    if (estado.filtrosAberto) {
      evento.preventDefault();
      return fecharFiltros(true);
    }
    if (estado.filtroDataAberto) {
      evento.preventDefault();
      return fecharFiltroData(true);
    }
    if (estado.tela === "ranking" && !estado.detFechado) {
      evento.preventDefault();
      return fecharDetalhe(true);
    }
  }

  if (evento.key === "Enter" && (evento.ctrlKey || evento.metaKey) && estado.tela === "nova" && estado.etapaWizard === 2) {
    evento.preventDefault();
    return classificar();
  }

  if (estado.tela !== "ranking" || !estado.ranking || estado.filtrosAberto || evento.target?.matches?.("input, textarea, select")) return;

  const lista = estado.filtrados || [];
  const pos = lista.findIndex((l) => l.lead_id === estado.selId);
  if (evento.key === "ArrowDown") {
    evento.preventDefault();
    selecionarLead(lista[Math.min(pos + 1, lista.length - 1)]?.lead_id ?? null);
  } else if (evento.key === "ArrowUp") {
    evento.preventDefault();
    selecionarLead(lista[Math.max(pos - 1, 0)]?.lead_id ?? null);
  } else if ((evento.key === "w" || evento.key === "W") && !evento.ctrlKey && !evento.metaKey) {
    const lead = lista[pos];
    if (lead) abrirWhatsappDoLead(lead);
  } else if ((evento.key === "c" || evento.key === "C") && !evento.ctrlKey && !evento.metaKey && !window.getSelection()?.toString()) {
    const lead = lista[pos];
    if (lead) copiarTexto(abordagemAtivaDoLead(lead) || `${lead.empresa} — ${lead.motivo}`, null);
  }
});

// ---------- Inicialização ----------

iniciarDivisorRanking();

(async () => {
  try {
    estado.info = await buscarJson("/api/info");
    const disponiveis = estado.info.prompts_disponiveis || [];
    estado.opcoes.versao_prompt = disponiveis.includes("v5") ? "v5" : estado.info.versao_prompt || "v4";
  } catch {
    mostrarTela("nova");
    mostrarErroNova("Não consegui falar com o servidor. Abra a tela pelo arquivo iniciar.bat.", 1);
    return;
  }
  preencherControlesAvancado();
  desenharConfig();
  await aplicarRota();
})();
