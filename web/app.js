// Vitra — tela de classificação. JavaScript puro, sem biblioteca e sem build.
// Regra de segurança: todo texto que vem do CSV ou do histórico entra com textContent, nunca como HTML.
// Assim um CSV feito de má-fé não consegue executar código nesta página.

const $ = (seletor) => document.querySelector(seletor);

const estado = {
  info: null, // o que /api/info devolve: modelo, versão do prompt, limites e listas de colunas
  arquivo: null, // o CSV escolhido (File ou Blob)
  nomeArquivo: "",
  linhas: 0,
  ranking: null, // a resposta final de /classificar, ou uma análise aberta do histórico
  modoDoRanking: null, // "llm" ou "regras": o modo que gerou o ranking na tela
  metaDoRanking: null, // modelo e versão do prompt que geraram o ranking na tela
  doHistorico: null, // data da análise, quando o ranking foi aberto do histórico
  filtro: "todos",
  selId: null, // lead_id do lead aberto no painel de detalhe
  ocupado: false,
  abortador: null,
  feitos: 0,
  doCache: 0,
  ultimoEvento: 0,
  tela: null, // a tela visível: dashboard, nova, analisados ou config
};

// Cria um elemento. "text" vira textContent; o resto vira atributo.
function el(tag, atributos = {}, ...filhos) {
  const no = document.createElement(tag);
  for (const [nome, valor] of Object.entries(atributos)) {
    if (nome === "text") no.textContent = valor;
    else if (nome === "class") no.className = valor;
    else no.setAttribute(nome, valor);
  }
  no.append(...filhos.filter((filho) => filho != null));
  return no;
}

const numero = (n) => n.toLocaleString("pt-BR");
const plural = (n, um, varios) => `${numero(n)} ${n === 1 ? um : varios}`;
const nota = (n) => (n == null ? "—" : n.toFixed(1).replace(".", ","));
const simNao = (valor) => (valor ? "sim" : "não");
const modoEscolhido = () => $("input[name=classificador]:checked").value;
const diverge = (lead) => lead.bom_lead !== lead.bom_lead_regras;
const dataCurta = (iso) => new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
const porcento = (parte, todo) => (todo ? Math.round((100 * parte) / todo) : 0);

function anunciar(texto) {
  $("#status").textContent = texto; // lido por leitores de tela
}

function mostrarErro(texto) {
  const caixa = $("#aviso-erro");
  caixa.replaceChildren(el("b", { text: "ATENÇÃO" }), " ", texto); // o espaço separa o rótulo do texto para leitores de tela
  caixa.hidden = false;
}

async function buscarJson(caminho) {
  const resposta = await fetch(caminho);
  if (!resposta.ok) throw new Error(`erro ${resposta.status}`);
  return resposta.json();
}

// ---------- menu ----------

const shell = $("#shell");
const telaEstreita = window.matchMedia("(max-width: 760px)");

function guardar(chave, valor) {
  try {
    localStorage.setItem(chave, valor);
  } catch {
    // navegador sem localStorage: o menu só não lembra o estado
  }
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
  } catch {
    // navegador sem localStorage
  }
}

function abrirMenu(aberto, lembrar = true) {
  shell.dataset.menu = aberto ? "aberto" : "fechado";
  const botao = $("#menu-botao");
  const rotulo = aberto ? "Fechar menu" : "Abrir menu";
  botao.setAttribute("aria-expanded", String(aberto));
  botao.setAttribute("aria-label", rotulo);
  botao.title = rotulo;
  botao.querySelector("use").setAttribute("href", `assets/icones.svg#i-panel-left-${aberto ? "close" : "open"}`);
  // Na tela estreita o menu aberto cobre o conteúdo: ele não vira preferência.
  if (lembrar && !telaEstreita.matches) guardar("vitra-menu", aberto ? "aberto" : "fechado");
}

$("#menu-botao").addEventListener("click", () => abrirMenu(shell.dataset.menu !== "aberto"));
telaEstreita.addEventListener("change", () => abrirMenu(!telaEstreita.matches && lembrado("vitra-menu") !== "fechado", false));

// O indicador vinho desliza até o item ativo (receita "tabs sliding" da transitions.dev, na vertical).
function moverIndicador(animar) {
  const ind = $(".nav-ind");
  const ativo = document.querySelector(".nav-item[aria-current=page]");
  if (!ativo) return (ind.style.opacity = "0");
  const posicao = () => {
    ind.style.opacity = "1";
    ind.style.transform = `translateY(${ativo.parentElement.offsetTop}px)`;
    ind.style.height = `${ativo.offsetHeight}px`;
  };
  if (animar) return posicao();
  ind.style.transition = "none";
  posicao();
  void ind.offsetHeight; // força o navegador a aplicar a posição antes de devolver a transição
  ind.style.transition = "";
}

window.addEventListener("resize", () => moverIndicador(false));

// ---------- telas ----------

const TELAS = ["dashboard", "nova", "analisados", "dicas", "config"];
const TITULOS = { dashboard: "#h-dashboard", nova: "#titulo", analisados: "#h-analisados", dicas: "#h-dicas", config: "#h-config" };

function mostrarTela(nome) {
  if (!TELAS.includes(nome)) nome = "dashboard";
  const primeira = estado.tela === null;
  estado.tela = nome;
  document.querySelectorAll(".tela").forEach((tela) => {
    const visivel = tela.dataset.tela === nome;
    tela.hidden = !visivel;
    tela.classList.toggle("entra", visivel && !primeira);
  });
  document.querySelectorAll(".nav-item").forEach((item) => {
    if (item.dataset.tela === nome) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  });
  moverIndicador(!primeira);
  $("#conteudo").scrollTop = 0;
  if (telaEstreita.matches) abrirMenu(false, false);
  if (!primeira) $(TITULOS[nome]).focus({ preventScroll: true }); // o leitor de tela anuncia a tela nova
  if (nome === "dashboard") desenharPainel();
  if (nome === "analisados") desenharHistorico();
}

const telaDoEndereco = () => location.hash.replace(/^#\/?/, "") || "dashboard";
window.addEventListener("hashchange", () => mostrarTela(telaDoEndereco()));

function irPara(nome) {
  if (telaDoEndereco() === nome) mostrarTela(nome);
  else location.hash = `#/${nome}`;
}

// ---------- números que mudam (receita "number pop-in" da transitions.dev) ----------

function trocarNumero(alvo, texto) {
  const antigo = alvo.dataset.valor ?? "";
  if (antigo === texto) return;
  alvo.dataset.valor = texto;
  alvo.setAttribute("aria-label", texto); // o leitor de tela lê o número inteiro, não cada dígito
  let iguais = 0;
  while (iguais < antigo.length && iguais < texto.length && antigo[iguais] === texto[iguais]) iguais++;
  alvo.classList.remove("animando");
  alvo.replaceChildren(
    ...[...texto].map((caractere, i) => {
      const novo = el("span", { class: "dig", "aria-hidden": "true", text: caractere });
      if (i < iguais || !/\d/.test(caractere)) {
        novo.dataset.igual = "";
        return novo;
      }
      const casa = el("span", { class: "dig-casa", "aria-hidden": "true" });
      const doFim = texto.length - 1 - i;
      if (doFim < 2) casa.dataset.atraso = String(2 - doFim);
      const velho = antigo[antigo.length - (texto.length - i)];
      if (velho && /\d/.test(velho)) casa.append(el("span", { class: "dig-velho", text: velho }));
      casa.append(novo);
      return casa;
    }),
  );
  void alvo.offsetHeight; // reinicia a animação
  alvo.classList.add("animando");
}

// ---------- dashboard ----------

async function desenharPainel() {
  let painel;
  try {
    painel = await buscarJson("/api/painel");
  } catch {
    $("#dash-sub").textContent = "Não consegui ler o histórico. Confira se o servidor está aberto.";
    return;
  }
  const vazio = painel.arquivos === 0;
  $("#dash-vazio").hidden = !vazio;
  $("#dash-dados").hidden = vazio;
  $("#dash-sub").textContent = vazio
    ? "Ainda não há análises no histórico."
    : `${plural(painel.arquivos, "análise", "análises")} · última em ${dataCurta(painel.ultimas[0].data)}`;
  if (vazio) return;

  const cartoes = [
    ["arquivos", "Arquivos analisados", numero(painel.arquivos), `${numero(painel.llm)} com LLM · ${numero(painel.regras)} com regras`],
    ["empresas", "Empresas analisadas", numero(painel.empresas), "cada empresa conta uma vez"],
    ["nota", "Nota média", nota(painel.nota_media), `de ${plural(painel.com_nota, "empresa com nota", "empresas com nota")}`],
    ["bons", "Bons leads", `${porcento(painel.bons, painel.empresas)}%`, `${plural(painel.bons, "empresa", "empresas")} valem o contato`],
  ];
  const kpis = $("#kpis");
  if (!kpis.children.length) {
    kpis.replaceChildren(
      ...cartoes.map(([id, rotulo]) =>
        el("div", { class: "kpi" }, el("div", { class: "k", text: rotulo }), el("div", { class: "v", "data-kpi": id }), el("div", { class: "base", "data-base": id })),
      ),
    );
  }
  cartoes.forEach(([id, , valor, base]) => {
    trocarNumero(kpis.querySelector(`[data-kpi="${id}"]`), valor);
    kpis.querySelector(`[data-base="${id}"]`).textContent = base;
  });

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
    barra("Descartar", painel.empresas - painel.bons, painel.empresas, "nao"),
  );
  $("#modos").replaceChildren(
    barra("LLM", painel.llm, painel.arquivos, "llm"),
    barra("Regras", painel.regras, painel.arquivos, "regras"),
    el("p", { class: "nota", text: `${plural(painel.do_cache, "lead veio", "leads vieram")} do cache, sem gastar pedido à API.` }),
  );
  desenharLinhasDoHistorico($("#ultimas"), painel.ultimas);
}

// ---------- analisados ----------

const COLUNAS_DO_HISTORICO = [["Data"], ["Arquivo"], ["Modo"], ["Leads", "r"], ["Bons", "r"], ["Nota média", "r"]];
document.querySelectorAll(".cab-hist").forEach((linha) =>
  linha.replaceChildren(...COLUNAS_DO_HISTORICO.map(([rotulo, classe]) => el("th", { scope: "col", class: classe || "", text: rotulo }))),
);

function desenharLinhasDoHistorico(corpo, resumos) {
  corpo.replaceChildren(
    ...resumos.map((item) =>
      el(
        "tr",
        { "data-id": item.id },
        el("td", { class: "num", text: dataCurta(item.data) }),
        el("td", { class: "nm" }, el("button", { type: "button", title: item.arquivo, text: item.arquivo }), el("small", { text: item.classificador === "llm" ? `prompt ${item.versao_prompt}` : "regras em código" })),
        el("td", {}, el("span", { class: `badge ${item.classificador === "llm" ? "b-llm" : "b-nao"}`, text: item.classificador === "llm" ? "LLM" : "regras" })),
        el("td", { class: "num r", text: numero(item.leads) }),
        el("td", { class: "num r", text: `${numero(item.bons)} · ${porcento(item.bons, item.leads)}%` }),
        el("td", { class: "num r", text: nota(item.nota_media) }),
      ),
    ),
  );
}

async function desenharHistorico() {
  let lista;
  try {
    lista = await buscarJson("/api/historico");
  } catch {
    $("#hist-sub").textContent = "Não consegui ler o histórico. Confira se o servidor está aberto.";
    return;
  }
  $("#hist-vazio").hidden = lista.length > 0;
  $("#hist-tabela").hidden = lista.length === 0;
  $("#hist-sub").textContent = lista.length ? `${plural(lista.length, "análise gravada", "análises gravadas")} · selecione uma para abrir o ranking` : "";
  desenharLinhasDoHistorico($("#hist-linhas"), lista);
}

async function abrirAnalise(id) {
  let analise;
  try {
    analise = await buscarJson(`/api/historico/${encodeURIComponent(id)}`);
  } catch {
    return anunciar("Não consegui abrir esta análise.");
  }
  estado.ranking = analise.ranking;
  estado.modoDoRanking = analise.classificador;
  estado.metaDoRanking = { modelo: analise.modelo, versao_prompt: analise.versao_prompt };
  estado.doHistorico = analise.data;
  estado.nomeArquivo = analise.arquivo;
  estado.filtro = "todos";
  estado.selId = analise.ranking[0]?.lead_id ?? null;
  estado.feitos = analise.ranking.length;
  estado.doCache = analise.ranking.filter((lead) => lead.do_cache).length;
  irPara("nova");
  desenharTudo();
  anunciar(`Análise de ${dataCurta(analise.data)} aberta, com ${analise.ranking.length} leads.`);
}

document.querySelectorAll("#ultimas, #hist-linhas").forEach((corpo) =>
  corpo.addEventListener("click", (evento) => {
    const linha = evento.target.closest("tr[data-id]");
    if (linha) abrirAnalise(linha.dataset.id);
  }),
);

// ---------- etapa 1: arquivo ----------

async function carregarArquivo(arquivo, nome) {
  if (!estado.info) return mostrarErro("Não consegui falar com o servidor. Abra a tela pelo arquivo iniciar.bat.");
  const texto = (await arquivo.text()).replace(/^﻿/, "");
  const linhas = texto.split(/\r?\n/).filter((linha) => linha.trim());
  const colunas = (linhas[0] || "").split(";");

  estado.arquivo = arquivo;
  estado.nomeArquivo = nome;
  estado.linhas = Math.max(linhas.length - 1, 0);
  estado.ranking = null;
  estado.doHistorico = null;
  estado.selId = null;

  $("#arq-nome").textContent = nome;
  $("#arq-conta").textContent = `${plural(estado.linhas, "linha", "linhas")} · ${plural(colunas.length, "coluna", "colunas")}`;
  const enviadas = new Set(estado.info.colunas_enviadas);
  const simOuNao = new Set(estado.info.colunas_sim_ou_nao);
  $("#arq-colunas").replaceChildren(
    ...colunas.map((coluna) => {
      if (enviadas.has(coluna)) return el("span", { text: coluna });
      if (simOuNao.has(coluna)) return el("span", { class: "simnao", text: `${coluna} · sim/não` });
      return el("span", { class: "off", text: coluna });
    }),
  );
  $("#resumo-arquivo").hidden = false;
  $("#aviso-erro").hidden = true;
  const avisoArq = $("#aviso-exemplo-arq");
  if (avisoArq) {
    const ehExemplo = nome === "leads_ficticios.csv";
    avisoArq.hidden = !ehExemplo;
    if (ehExemplo) {
      avisoArq.replaceChildren(
        el("b", { text: "DADOS DE TESTE" }),
        " Estas 30 empresas não são reais. Elas foram criadas apenas para testar as ferramentas do Vitra.",
      );
    }
  }
  anunciar(`Arquivo ${nome} carregado, com ${estado.linhas} linhas.`);
  desenharTudo();
}

$("#arquivo").addEventListener("change", (evento) => {
  const arquivo = evento.target.files[0];
  if (arquivo) carregarArquivo(arquivo, arquivo.name);
});

$("#exemplo").addEventListener("click", async () => {
  const resposta = await fetch("/api/exemplo");
  if (!resposta.ok) return mostrarErro("Não consegui carregar os dados de exemplo.");
  carregarArquivo(await resposta.blob(), "leads_ficticios.csv");
});

const area = $("#drop");
area.addEventListener("dragover", (evento) => {
  evento.preventDefault();
  area.classList.add("sobre");
});
area.addEventListener("dragleave", () => area.classList.remove("sobre"));
area.addEventListener("drop", (evento) => {
  evento.preventDefault();
  area.classList.remove("sobre");
  const arquivo = evento.dataTransfer.files[0];
  if (arquivo) carregarArquivo(arquivo, arquivo.name);
});

// ---------- etapa 2: modo e chave (tela Configuração) ----------

function desenharModo() {
  const info = estado.info;
  const llm = modoEscolhido() === "llm";
  $("#bloco-chave").hidden = !llm;
  $("#aviso-limites").hidden = !llm;
  $("#nav-modo").textContent = `v${info.versao} · ${llm ? info.modelo : "Regras em código"}`;
  $("#nota-modo").textContent = llm
    ? `A LLM (${info.modelo}) aplica o critério do prompt ${info.versao_prompt} e escreve o motivo de cada lead. É uma ferramenta auxiliar: IAs podem cometer erros.`
    : "As regras do especialista, em código. Sem chave, sem internet e sem limite. Ferramenta auxiliar para priorizar contatos.";
  $("#nota-chave").textContent = info.chave_no_env
    ? "Há uma chave no arquivo .env da sua máquina. Este campo é opcional. O servidor não salva a chave."
    : "Cole a sua chave gratuita do Groq. Ela vale só para este pedido. O servidor não salva a chave.";
  $("#aviso-limites").replaceChildren(
    el("b", { text: "CUIDADO" }),
    " ",
    `A chave gratuita aceita ${numero(info.pedidos_por_dia)} pedidos por dia e ${numero(info.tokens_por_minuto)} tokens por minuto. ` +
      `Cada lead novo gasta um pedido. Um CSV com mais de ${numero(info.pedidos_por_dia)} leads novos não termina em um dia. ` +
      "Na prática, cerca de 90 a 100 leads novos levam de 12 a 14 minutos por causa das pausas do limite por minuto. " +
      "Leads já classificados vêm do cache. O modo regras não tem limite.",
  );
}

function desenharSistema() {
  const info = estado.info;
  const linha = (rotulo, valor) => [el("dt", { text: rotulo }), el("dd", { text: valor })];
  $("#sistema").replaceChildren(
    ...linha("versão", `v${info.versao}`),
    ...linha("modelo", info.modelo),
    ...linha("prompt", info.versao_prompt),
    ...linha("chave no .env", simNao(info.chave_no_env)),
    ...linha("campos enviados", numero(info.campos_para_llm.length)),
  );
  $("#campos").replaceChildren(...info.campos_para_llm.map((campo) => el("span", { text: campo })));
}

document.querySelectorAll("input[name=classificador]").forEach((radio) => radio.addEventListener("change", desenharTudo));
$("#chave").addEventListener("input", desenharEtapas);

// ---------- etapa 3: classificar ----------

function tratarEvento(evento) {
  estado.ultimoEvento = Date.now();
  $("#aviso-espera").hidden = true;
  if (evento.erro) return mostrarErro(evento.erro);
  if (evento.ranking) {
    estado.ranking = evento.ranking;
    estado.modoDoRanking = modoEscolhido();
    estado.metaDoRanking = { modelo: estado.info.modelo, versao_prompt: estado.info.versao_prompt };
    estado.doHistorico = null;
    estado.filtro = "todos";
    estado.selId = evento.ranking[0]?.lead_id ?? null;
    estado.feitos = evento.ranking.length;
    estado.doCache = evento.ranking.filter((lead) => lead.do_cache).length;
    const gravado = evento.historico_id ? " Gravado no histórico." : " Não consegui gravar no histórico.";
    return anunciar(`Ranking pronto, com ${evento.ranking.length} leads.${gravado}`);
  }
  estado.feitos = evento.feitos;
  if (evento.do_cache) estado.doCache += 1;
  $("#prog").max = evento.total;
  $("#prog").value = evento.feitos;
  $("#prog-conta").textContent = `${evento.feitos}/${evento.total}`;
  desenharEtapas();
}

async function classificar() {
  if (estado.ocupado || $("#classificar").disabled) return;
  estado.ocupado = true;
  estado.feitos = 0;
  estado.doCache = 0;
  estado.ultimoEvento = Date.now();
  $("#aviso-erro").hidden = true;
  $("#prog").value = 0;
  $("#prog-conta").textContent = "";
  desenharTudo();
  anunciar("Classificação iniciada.");

  const corpo = new FormData();
  corpo.append("arquivo", estado.arquivo, estado.nomeArquivo);
  corpo.append("classificador", modoEscolhido());
  const chave = $("#chave").value.trim();
  if (modoEscolhido() === "llm" && chave) corpo.append("chave", chave);

  let cancelada = false;
  estado.abortador = new AbortController();
  try {
    const resposta = await fetch("/classificar", { method: "POST", body: corpo, signal: estado.abortador.signal });
    if (!resposta.ok) {
      const detalhe = (await resposta.json().catch(() => null))?.detail;
      mostrarErro(typeof detalhe === "string" ? detalhe : `O servidor recusou o pedido (erro ${resposta.status}).`);
    } else {
      // A resposta chega aos poucos, uma linha JSON por lead.
      const leitor = resposta.body.getReader();
      const decodificador = new TextDecoder();
      let resto = "";
      for (;;) {
        const { value, done } = await leitor.read();
        if (done) break;
        resto += decodificador.decode(value, { stream: true });
        const partes = resto.split("\n");
        resto = partes.pop();
        partes.filter((parte) => parte.trim()).forEach((parte) => tratarEvento(JSON.parse(parte)));
      }
      if (resto.trim()) tratarEvento(JSON.parse(resto));
    }
  } catch (erro) {
    if (erro?.name === "AbortError") {
      cancelada = true;
    } else {
      mostrarErro("A conexão com o servidor caiu. Os leads já classificados estão no cache. Classifique de novo.");
    }
  }
  estado.abortador = null;
  estado.ocupado = false;
  if (cancelada) {
    $("#prog").value = 0;
    $("#prog-conta").textContent = "";
    $("#aviso-espera").replaceChildren(
      el("b", { text: "CANCELADO" }),
      " Classificação interrompida. Os leads já processados ficaram salvos no cache.",
    );
    $("#aviso-espera").hidden = false;
    anunciar("Classificação cancelada.");
  } else {
    $("#aviso-espera").hidden = true;
  }
  desenharTudo();
}

function cancelarClassificacao() {
  if (estado.ocupado) {
    estado.abortador?.abort();
    return;
  }
  if (!estado.arquivo) return;
  estado.arquivo = null;
  estado.linhas = 0;
  if (!estado.ranking) estado.nomeArquivo = "";
  $("#arquivo").value = "";
  $("#resumo-arquivo").hidden = true;
  const avisoArq = $("#aviso-exemplo-arq");
  if (avisoArq) avisoArq.hidden = true;
  $("#aviso-erro").hidden = true;
  $("#aviso-espera").hidden = true;
  $("#prog").value = 0;
  $("#prog-conta").textContent = "";
  desenharTudo();
  anunciar("Envio de arquivo cancelado.");
}

$("#classificar").addEventListener("click", classificar);
$("#cancelar-classificacao")?.addEventListener("click", cancelarClassificacao);

// Sem notícia por alguns segundos, a causa provável é a espera do limite por minuto.
setInterval(() => {
  const parado = Math.round((Date.now() - estado.ultimoEvento) / 1000);
  if (!estado.ocupado || parado < 6) return;
  $("#aviso-espera").replaceChildren(
    el("b", { text: "CUIDADO" }),
    " ",
    `Sem resposta há ${parado} s. A API deve estar pedindo espera pelo limite por minuto. O que já foi classificado está no cache.`,
  );
  $("#aviso-espera").hidden = false;
}, 1000);

// Estimativa baseada na medição real na chave gratuita do Groq (92 leads novos em 12 a 14 min).
function estimativaTempo(linhas) {
  if (linhas <= 15) return "No modo LLM gratuito, até 15 leads novos costumam terminar em menos de 2 min. Leads já no cache são imediatos.";
  const min = Math.max(1, Math.round((linhas * 7.8) / 60));
  const max = Math.max(min + 1, Math.round((linhas * 9.2) / 60));
  return `No modo LLM gratuito, ${plural(linhas, "lead novo pode", "leads novos podem")} levar cerca de ${min} a ${max} min (pausas do limite por minuto). Leads já no cache são imediatos.`;
}

// ---------- etapas ----------

function desenharEtapas() {
  const info = estado.info;
  const llm = modoEscolhido() === "llm";
  const temChave = Boolean($("#chave").value.trim());
  const feito = {
    1: Boolean(estado.arquivo),
    2: !llm || temChave || info.chave_no_env,
    3: Boolean(estado.ranking),
    4: false,
  };
  const texto = {
    1: estado.arquivo ? plural(estado.linhas, "linha lida", "linhas lidas") : "nenhum arquivo",
    2: !llm ? "regras, sem chave" : temChave ? "chave só neste pedido" : info.chave_no_env ? "chave do arquivo .env" : "falta a chave",
    3: estado.ocupado
      ? `classificando ${estado.feitos} de ${estado.linhas}`
      : estado.ranking
        ? `${estado.feitos} leads` + (estado.modoDoRanking === "llm" ? ` · ${estado.doCache} do cache` : "")
        : "aguardando",
    4: estado.ranking ? "ranking pronto" : "depois da classificação",
  };
  const atual = [1, 2, 3, 4].find((n) => !feito[n]);
  document.querySelectorAll(".stp").forEach((item) => {
    const n = Number(item.dataset.etapa);
    item.classList.toggle("done", feito[n]);
    item.classList.toggle("on", n === atual);
    item.querySelector(".c").textContent = feito[n] ? "✓" : n;
    item.querySelector("small").textContent = texto[n];
    if (n === atual) item.setAttribute("aria-current", "step");
    else item.removeAttribute("aria-current");
  });

  const botao = $("#classificar");
  botao.disabled = estado.ocupado || !feito[1] || !feito[2];
  const botaoCancelar = $("#cancelar-classificacao");
  if (botaoCancelar) botaoCancelar.hidden = !(estado.ocupado || Boolean(estado.arquivo));
  // Um só botão principal por tela: "Classificar" antes do ranking, "Baixar" depois.
  botao.className = estado.ranking ? "btn btn-sec" : "btn btn-pri";
  botao.firstChild.textContent = estado.ocupado ? "Classificando… " : estado.ranking ? "Classificar de novo " : "Classificar ";
  $("#prog-rotulo").textContent = llm ? `prompt ${info.versao_prompt} · temp 0` : "regras em código";
  const notaTempo = $("#nota-tempo");
  if (notaTempo) {
    const mostrarTempo = llm && Boolean(estado.arquivo) && estado.linhas > 0 && !estado.ocupado;
    notaTempo.hidden = !mostrarTempo;
    if (mostrarTempo) notaTempo.textContent = estimativaTempo(estado.linhas);
  }
  const avisoSemChave = $("#aviso-sem-chave");
  if (avisoSemChave) {
    const semChave = llm && !temChave && !info.chave_no_env;
    avisoSemChave.hidden = !semChave;
    if (semChave) {
      avisoSemChave.replaceChildren(
        el("b", { text: "CHAVE PRÓPRIA" }),
        " Para classificar com IA, informe a sua chave gratuita do Groq em ",
        el("a", { class: "lnk", href: "#/config", text: "Configuração" }),
        " (ou troque para o modo Regras, que roda offline e sem chave).",
      );
    }
  }
}

// ---------- etapa 4: ranking ----------

function listaFiltrada() {
  const filtro = estado.filtro;
  return estado.ranking.filter(
    (lead) => filtro === "todos" || (filtro === "div" ? diverge(lead) : lead.bom_lead && lead.prioridade === Number(filtro[1])),
  );
}

function seloPrioridade(lead) {
  return el("span", { class: `prio p${lead.prioridade}`, title: `Prioridade ${lead.prioridade}`, text: `P${lead.prioridade}` });
}

function seloVeredito(bom) {
  return el("span", { class: `badge ${bom ? "b-sim" : "b-nao"}`, text: bom ? "bom lead" : "descartar" });
}

function seloOferta(tipo) {
  if (tipo === "site_novo") return el("span", { class: "badge b-oferta-novo", text: "site novo" });
  if (tipo === "melhoria_site") return el("span", { class: "badge b-oferta-melhoria", text: "melhoria de site" });
  return null;
}

function canalSugerido(lead) {
  if (lead.tem_whatsapp) return "WhatsApp";
  if (lead.tem_instagram || lead.site_so_rede_social) return "Instagram";
  if (lead.tem_email) return "E-mail";
  if (lead.tem_facebook) return "Facebook";
  if (lead.tem_linkedin) return "LinkedIn";
  if (lead.tipo_telefone) return lead.tipo_telefone === "fixo" ? "Telefone fixo" : "Telefone";
  return null;
}

async function copiarAbordagem(texto, botao) {
  try {
    await navigator.clipboard.writeText(texto);
  } catch {
    const tmp = el("textarea", { class: "so-leitor" });
    tmp.value = texto;
    document.body.append(tmp);
    tmp.select();
    document.execCommand("copy");
    tmp.remove();
  }
  botao.textContent = "Copiado ✓";
  anunciar("Abordagem copiada.");
  setTimeout(() => {
    if (botao.isConnected) botao.textContent = "Copiar abordagem";
  }, 1800);
}

function textoDoSite(lead) {
  if (!lead.tem_site) return ["sem site", "site-s"];
  return lead.site_so_rede_social ? ["só rede social", "site-s"] : ["tem site", "site-t"];
}

function desenharRanking() {
  const temRanking = Boolean(estado.ranking);
  $("#resultado").hidden = !temRanking;
  $("#vazio").hidden = temRanking;
  $("#baixar").hidden = !temRanking;
  if (!temRanking) {
    $("#titulo").textContent = "Nova análise";
    $("#sub").textContent = estado.arquivo ? "Arquivo carregado. Confira o modo em Configuração e classifique." : "Envie um CSV para começar.";
    return desenharDetalhe();
  }

  const leads = estado.ranking;
  const llm = estado.modoDoRanking === "llm";
  const meta = estado.metaDoRanking;
  const bons = leads.filter((lead) => lead.bom_lead).length;
  const divergencias = leads.filter(diverge).length;
  const origem = estado.doHistorico ? ` · do histórico, ${dataCurta(estado.doHistorico)}` : "";
  $("#titulo").textContent = "Leads classificados";
  $("#sub").textContent =
    (llm ? `${numero(leads.length)} leads · prompt ${meta.versao_prompt} · ${meta.modelo}` : `${numero(leads.length)} leads · regras do especialista em código`) + origem;

  const cartao = (rotulo, valor, base) =>
    el("div", { class: "m" }, el("div", { class: "k", text: rotulo }), el("div", { class: "v", text: valor }), el("div", { class: "base", text: base }));
  $("#metricas").replaceChildren(
    cartao("Leads", numero(leads.length), estado.nomeArquivo),
    cartao("Bons leads", numero(bons), `${porcento(bons, leads.length)}% do arquivo`),
    llm
      ? cartao("Do cache", numero(estado.doCache), `${numero(leads.length - estado.doCache)} pedidos novos à API`)
      : cartao("Pedidos à API", "0", "modo regras, sem custo"),
    llm ? cartao("Divergências", numero(divergencias), "LLM ≠ regras") : cartao("Divergências", "—", "só no modo LLM"),
  );

  const avisoEscopo = $("#aviso-escopo");
  if (avisoEscopo) {
    const abertura = llm
      ? "Use o Vitra como ferramenta auxiliar para apoiar o contato com clientes. A análise é feita por IA, que pode cometer erros, e não substitui a sua avaliação comercial."
      : "Use o Vitra como ferramenta auxiliar para apoiar o contato com clientes. A classificação segue regras fixas sobre dados objetivos do CSV e não substitui a sua avaliação comercial.";
    avisoEscopo.replaceChildren(
      el("b", { text: "AVISO" }),
      " ",
      `${abertura} ` +
        "O veredito usa só nota no Google Maps, existência de site próprio ou rede social e quantidade de canais (WhatsApp, e-mail, Instagram, Facebook e LinkedIn). " +
        "O Vitra não abre sites nem redes sociais, não lê comentários do Maps, não verifica se a empresa é franquia, não avalia o atendimento e não entra em contato com nenhum lead.",
    );
  }
  const avisoExemplo = $("#aviso-exemplo");
  if (avisoExemplo) {
    const ehExemplo = estado.nomeArquivo === "leads_ficticios.csv";
    avisoExemplo.hidden = !ehExemplo;
    if (ehExemplo) {
      avisoExemplo.replaceChildren(
        el("b", { text: "DADOS DE TESTE" }),
        " Estas 30 empresas não são reais. Elas foram criadas apenas para testar as ferramentas do Vitra (nomes, endereços, domínios .example e telefones são inventados).",
      );
    }
  }

  const conta = (prioridade) => leads.filter((lead) => lead.bom_lead && lead.prioridade === prioridade).length;
  const opcoes = [
    ["todos", "Todos", leads.length],
    ["p1", "Prioridade 1", conta(1)],
    ["p2", "Prioridade 2", conta(2)],
    ["p3", "Prioridade 3", conta(3)],
  ];
  if (llm) opcoes.push(["div", "Divergências", divergencias]);
  $("#filtros").replaceChildren(
    ...opcoes.map(([chave, rotulo, n]) =>
      el("button", { type: "button", class: "chip", "data-f": chave, "aria-pressed": String(estado.filtro === chave) }, rotulo, el("span", { class: "n", text: numero(n) })),
    ),
  );

  const colunas = [["Prio"], ["Lead"], ["Veredito"], ["Site"], ["Nota", "r"], ["Avaliações", "r"]];
  if (llm) colunas.push(["Regras"]);
  $("#cabecalho").replaceChildren(...colunas.map(([rotulo, classe]) => el("th", { scope: "col", class: classe || "", text: rotulo })));

  $("#linhas").replaceChildren(
    ...listaFiltrada().map((lead) => {
      const [site, classeSite] = textoDoSite(lead);
      const linha = el(
        "tr",
        { "data-id": lead.lead_id, class: lead.lead_id === estado.selId ? "sel" : "", "aria-current": String(lead.lead_id === estado.selId) },
        el("td", {}, seloPrioridade(lead)),
        el("td", { class: "nm" }, el("button", { type: "button", title: lead.empresa, text: lead.empresa }), el("small", { text: `${lead.categoria} · ${lead.bairro}` })),
        el("td", {}, seloVeredito(lead.bom_lead)),
        el("td", { class: classeSite, text: site }),
        el("td", { class: "num r", text: nota(lead.nota) }),
        el("td", { class: "num r", text: numero(lead.avaliacoes) }),
      );
      if (llm) linha.append(el("td", {}, el("span", { class: `agree ${diverge(lead) ? "no" : ""}`, text: diverge(lead) ? "diverge" : "concorda" })));
      return linha;
    }),
  );
  desenharDetalhe();
}

function desenharDetalhe() {
  const painel = $("#det");
  const lead = estado.ranking?.find((item) => item.lead_id === estado.selId);
  if (!lead) {
    const texto = estado.ranking ? "Selecione um lead para ver o motivo." : "O motivo de cada lead aparece aqui depois da classificação.";
    return painel.replaceChildren(el("p", { class: "det-vazio", text: texto }));
  }
  const llm = estado.modoDoRanking === "llm";
  const meta = estado.metaDoRanking;
  const secao = (titulo, ...filhos) => el("section", { class: "det-s" }, el("h3", { text: titulo }), ...filhos);

  const partes = [
    el(
      "div",
      { class: "det-h" },
      el("div", { class: "row" }, seloPrioridade(lead), seloVeredito(lead.bom_lead), lead.bom_lead ? seloOferta(lead.tipo_oferta) : null),
      el("h2", { text: lead.empresa }),
      el("div", { class: "loc", text: `${lead.categoria} · ${lead.bairro} · ${lead.cidade}/${lead.uf}` }),
    ),
  ];

  if (llm) {
    partes.push(
      secao(
        "Motivo · LLM",
        el("p", { class: "motivo", text: lead.motivo }),
        el(
          "div",
          { class: "meta" },
          el("span", { text: `prompt ${meta.versao_prompt}` }),
          "·",
          el("span", { text: meta.modelo }),
          "·",
          el("span", { class: lead.do_cache ? "cache" : "", text: lead.do_cache ? "do cache" : "pedido novo" }),
        ),
      ),
    );
    if (Array.isArray(lead.lacunas) && lead.lacunas.length) {
      partes.push(
        secao(
          "Pontos de atenção",
          el("ul", { class: "lacunas" }, ...lead.lacunas.map((ponto) => el("li", { text: ponto }))),
        ),
      );
    }
    if (lead.gancho_abordagem) {
      const canal = canalSugerido(lead);
      const botaoCopiar = el("button", { type: "button", class: "btn btn-sec btn-copiar", text: "Copiar abordagem" });
      botaoCopiar.addEventListener("click", () => copiarAbordagem(lead.gancho_abordagem, botaoCopiar));
      partes.push(
        secao(
          "Abordagem sugerida",
          el(
            "div",
            { class: "gancho-box" },
            el(
              "div",
              { class: "gancho-topo" },
              el("span", { class: "gancho-canal", text: canal ? `Canal sugerido: ${canal}` : "Abertura sugerida" }),
              botaoCopiar,
            ),
            el("p", { class: "gancho", text: lead.gancho_abordagem }),
          ),
        ),
      );
    }
    const prioDiverge = !diverge(lead) && lead.prioridade_regras != null && lead.prioridade !== lead.prioridade_regras;
    partes.push(
      secao(
        "LLM e regras",
        el(
          "div",
          { class: "cmp" },
          el("div", {}, el("div", { class: "who", text: "LLM" }), el("div", { class: "cmp-row" }, seloPrioridade(lead), seloVeredito(lead.bom_lead))),
          el(
            "div",
            {},
            el("div", { class: "who", text: "Regras" }),
            el("div", { class: "cmp-row" }, lead.prioridade_regras != null ? seloPrioridade({ prioridade: lead.prioridade_regras }) : null, seloVeredito(lead.bom_lead_regras)),
            el("div", { class: "rule", text: lead.motivo_regras }),
          ),
        ),
        diverge(lead)
          ? el("div", { class: "aviso cuidado" }, el("b", { text: "DIVERGE" }), " Revise este lead. A LLM e as regras deram vereditos diferentes.")
          : prioDiverge
            ? el("div", { class: "aviso info" }, el("b", { text: "PRIORIDADE" }), ` Os dois concordam no veredito, mas a LLM sugeriu P${lead.prioridade} e as regras P${lead.prioridade_regras}.`)
            : null,
      ),
      secao(
        "Dados enviados à LLM",
        el(
          "dl",
          {},
          ...estado.info.campos_para_llm.flatMap((campo) => {
            const valor = lead[campo];
            const texto = typeof valor === "boolean" ? simNao(valor) : campo === "nota" ? nota(valor) : valor === "" || valor == null ? "—" : String(valor);
            return [el("dt", { text: campo }), el("dd", { text: texto })];
          }),
        ),
      ),
    );
  } else {
    partes.push(secao("Motivo · regras", el("p", { class: "motivo regra", text: lead.motivo })));
  }

  partes.push(
    el("div", { class: "det-f" }, el("span", { class: "kbd", text: "↑" }), el("span", { class: "kbd", text: "↓" }), "navegar ·", el("span", { class: "kbd", text: "Esc" }), "fechar"),
  );
  painel.replaceChildren(...partes);
  painel.classList.remove("troca");
  void painel.offsetHeight; // reinicia a animação de troca do painel
  painel.classList.add("troca");
}

function selecionar(id) {
  estado.selId = id;
  document.querySelectorAll("#linhas tr").forEach((linha) => {
    linha.classList.toggle("sel", linha.dataset.id === id);
    linha.setAttribute("aria-current", String(linha.dataset.id === id));
    linha.style.animation = "none";
  });
  document.querySelector("#linhas tr.sel")?.scrollIntoView({ block: "nearest" });
  desenharDetalhe();
  // O painel inteiro lido a cada seta seria barulho para leitor de tela. Anuncia só o essencial.
  const lead = estado.ranking?.find((item) => item.lead_id === id);
  if (lead) anunciar(`${lead.empresa}, prioridade ${lead.prioridade}, ${lead.bom_lead ? "bom lead" : "descartar"}.`);
}

$("#filtros").addEventListener("click", (evento) => {
  const chip = evento.target.closest("[data-f]");
  if (!chip) return;
  estado.filtro = chip.dataset.f;
  const lista = listaFiltrada();
  if (!lista.some((lead) => lead.lead_id === estado.selId)) estado.selId = lista[0]?.lead_id ?? null;
  desenharRanking();
  document.querySelector(`[data-f="${estado.filtro}"]`)?.focus();
});

$("#linhas").addEventListener("click", (evento) => {
  const linha = evento.target.closest("tr");
  if (linha) selecionar(linha.dataset.id);
});

document.addEventListener("keydown", (evento) => {
  if (evento.key === "Escape" && telaEstreita.matches && shell.dataset.menu === "aberto") {
    abrirMenu(false, false);
    return $("#menu-botao").focus();
  }
  if (evento.key === "Enter" && (evento.ctrlKey || evento.metaKey)) {
    evento.preventDefault();
    if (estado.tela !== "nova") irPara("nova");
    return classificar();
  }
  if (estado.tela !== "nova" || !estado.ranking || evento.target.matches("input, textarea, select")) return;
  const lista = listaFiltrada();
  const posicao = lista.findIndex((lead) => lead.lead_id === estado.selId);
  let novo;
  if (evento.key === "ArrowDown") novo = lista[Math.min(posicao + 1, lista.length - 1)]?.lead_id;
  else if (evento.key === "ArrowUp") novo = lista[Math.max(posicao - 1, 0)]?.lead_id;
  else if (evento.key === "Escape") novo = null;
  else return;
  evento.preventDefault();
  selecionar(novo ?? null);
});

// ---------- baixar ----------

$("#baixar").addEventListener("click", () => {
  // Mesmo formato da linha de comando: ";" como separador, vírgula decimal e BOM, para abrir no Excel em português.
  const temBriefing = estado.ranking.some((lead) => lead.tipo_oferta || lead.gancho_abordagem);
  const colunas = ["posicao", "empresa", "categoria", "bairro", "cidade", "nota", "avaliacoes", "bom_lead", "prioridade", "motivo"];
  if (temBriefing) colunas.push("tipo_oferta", "lacunas", "gancho_abordagem");
  const celula = (valor) => {
    const texto = valor == null ? "" : Array.isArray(valor) ? valor.join(" | ") : String(valor);
    return /[;"\n\r]/.test(texto) ? `"${texto.replace(/"/g, '""')}"` : texto;
  };
  const linhas = estado.ranking.map((lead) =>
    colunas
      .map((coluna) => {
        if (coluna === "nota") return lead.nota == null ? "" : String(lead.nota).replace(".", ",");
        if (coluna === "bom_lead") return simNao(lead.bom_lead);
        return celula(lead[coluna]);
      })
      .join(";"),
  );
  const csv = "﻿" + [colunas.join(";"), ...linhas].join("\r\n");
  const link = el("a", { href: URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" })), download: estado.nomeArquivo.replace(/\.csv$/i, "") + "_ranqueado.csv" });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  anunciar("CSV ranqueado baixado.");
});

// ---------- redimensionar colunas (Nova análise) ----------

const novaApp = $("#nova-app");
const COLUNAS_NOVA = {
  side: { varCss: "--side-w", chave: "vitra-nova-side", min: 210, max: 520, seletor: "#painel-etapas", rotulo: "painel de etapas" },
  det: { varCss: "--det-w", chave: "vitra-nova-det", min: 240, max: 680, seletor: "#det", rotulo: "painel de detalhe" },
};
const MIN_MAIN = 340;
const largurasDesejadas = { side: null, det: null };

function lerLarguraSalva(lado) {
  const cfg = COLUNAS_NOVA[lado];
  const valor = Number(lembrado(cfg.chave));
  return Number.isFinite(valor) && valor >= cfg.min && valor <= cfg.max ? Math.round(valor) : null;
}

function atualizarAriaDivisores() {
  if (!novaApp) return;
  const larguraApp = novaApp.getBoundingClientRect().width;
  for (const [lado, cfg] of Object.entries(COLUNAS_NOVA)) {
    const divisor = novaApp.querySelector(`[data-divisor="${lado}"]`);
    const painel = $(cfg.seletor);
    if (!divisor || !painel) continue;
    const atual = Math.round(painel.getBoundingClientRect().width);
    if (atual > 0) divisor.setAttribute("aria-valuenow", String(atual));
    if (larguraApp > 900) {
      const outro = $(COLUNAS_NOVA[lado === "side" ? "det" : "side"].seletor).getBoundingClientRect().width;
      const maxReal = Math.max(cfg.min, Math.min(cfg.max, Math.floor(larguraApp - outro - MIN_MAIN - 2)));
      divisor.setAttribute("aria-valuemax", String(maxReal));
    }
  }
}

function limitesDaColuna(lado) {
  const cfg = COLUNAS_NOVA[lado];
  const larguraApp = novaApp.getBoundingClientRect().width;
  const outroLado = lado === "side" ? "det" : "side";
  const larguraOutro = $(COLUNAS_NOVA[outroLado].seletor).getBoundingClientRect().width;
  const maxDisponivel = Math.floor(larguraApp - larguraOutro - MIN_MAIN - 2);
  return { min: cfg.min, max: Math.max(cfg.min, Math.min(cfg.max, maxDisponivel)) };
}

function aplicarLarguraColuna(lado, largura, salvar = true) {
  const cfg = COLUNAS_NOVA[lado];
  const arredondada = Math.round(largura);
  novaApp.style.setProperty(cfg.varCss, `${arredondada}px`);
  if (salvar) {
    largurasDesejadas[lado] = arredondada;
    guardar(cfg.chave, String(arredondada));
  }
  atualizarAriaDivisores();
}

function restaurarColuna(lado, falar = true) {
  const cfg = COLUNAS_NOVA[lado];
  largurasDesejadas[lado] = null;
  novaApp.style.removeProperty(cfg.varCss);
  esquecer(cfg.chave);
  requestAnimationFrame(atualizarAriaDivisores);
  if (falar) anunciar(`Largura padrão do ${cfg.rotulo} restaurada.`);
}

function ajustarColunasAoEspaco() {
  if (!novaApp || document.body.classList.contains("redimensionando")) return;
  const larguraApp = novaApp.getBoundingClientRect().width;
  if (larguraApp <= 900) return;

  // Reaplica os valores desejados antes de conferir se ainda cabem junto do centro mínimo.
  for (const [lado, cfg] of Object.entries(COLUNAS_NOVA)) {
    if (largurasDesejadas[lado] != null) novaApp.style.setProperty(cfg.varCss, `${largurasDesejadas[lado]}px`);
    else novaApp.style.removeProperty(cfg.varCss);
  }

  let sideW = $("#painel-etapas").getBoundingClientRect().width;
  let detW = $("#det").getBoundingClientRect().width;
  const excesso = Math.ceil(sideW + detW + MIN_MAIN + 2 - larguraApp);
  if (excesso > 0) {
    const folgaSide = Math.max(0, sideW - COLUNAS_NOVA.side.min);
    const folgaDet = Math.max(0, detW - COLUNAS_NOVA.det.min);
    const folgaTotal = folgaSide + folgaDet;
    if (folgaTotal > 0) {
      const tirarSide = Math.min(folgaSide, Math.round((excesso * folgaSide) / folgaTotal));
      const tirarDet = Math.min(folgaDet, excesso - tirarSide);
      if (tirarSide > 0) novaApp.style.setProperty("--side-w", `${Math.round(sideW - tirarSide)}px`);
      if (tirarDet > 0) novaApp.style.setProperty("--det-w", `${Math.round(detW - tirarDet)}px`);
    }
  }
  atualizarAriaDivisores();
}

function iniciarDivisoresNova() {
  if (!novaApp) {
    // Se o navegador serviu um index.html antigo do cache junto do app.js novo, força 1 recarregamento limpo.
    try {
      if (!sessionStorage.getItem("vitra-recarregou")) {
        sessionStorage.setItem("vitra-recarregou", "1");
        location.replace(`/?v=${Date.now()}${location.hash}`);
      }
    } catch {
      // navegador sem sessionStorage
    }
    return;
  }
  try {
    sessionStorage.removeItem("vitra-recarregou");
  } catch {
    // navegador sem sessionStorage
  }
  for (const lado of Object.keys(COLUNAS_NOVA)) {
    const salva = lerLarguraSalva(lado);
    if (salva != null) {
      largurasDesejadas[lado] = salva;
      novaApp.style.setProperty(COLUNAS_NOVA[lado].varCss, `${salva}px`);
    }
  }

  novaApp.querySelectorAll(".divisor").forEach((divisor) => {
    const lado = divisor.dataset.divisor;
    const cfg = COLUNAS_NOVA[lado];
    if (!cfg) return;
    let arrasto = null;

    divisor.addEventListener("pointerdown", (evento) => {
      if (evento.pointerType === "mouse" && evento.button !== 0) return;
      if (novaApp.getBoundingClientRect().width <= 900) return;
      evento.preventDefault();
      const larguraInicial = $(cfg.seletor).getBoundingClientRect().width;
      const limites = limitesDaColuna(lado);
      arrasto = { id: evento.pointerId, xInicial: evento.clientX, larguraInicial, limites, atual: larguraInicial };
      divisor.setPointerCapture(evento.pointerId);
      divisor.classList.add("ativo");
      document.body.classList.add("redimensionando");
    });

    divisor.addEventListener("pointermove", (evento) => {
      if (!arrasto || evento.pointerId !== arrasto.id) return;
      const delta = evento.clientX - arrasto.xInicial;
      const alvo = lado === "side" ? arrasto.larguraInicial + delta : arrasto.larguraInicial - delta;
      const limitada = Math.min(arrasto.limites.max, Math.max(arrasto.limites.min, alvo));
      arrasto.atual = limitada;
      aplicarLarguraColuna(lado, limitada, false);
    });

    const encerrar = (evento) => {
      if (!arrasto || evento.pointerId !== arrasto.id) return;
      const final = arrasto.atual;
      arrasto = null;
      if (divisor.hasPointerCapture(evento.pointerId)) divisor.releasePointerCapture(evento.pointerId);
      divisor.classList.remove("ativo");
      document.body.classList.remove("redimensionando");
      aplicarLarguraColuna(lado, final, true);
    };
    divisor.addEventListener("pointerup", encerrar);
    divisor.addEventListener("pointercancel", encerrar);

    divisor.addEventListener("dblclick", () => restaurarColuna(lado));

    divisor.addEventListener("keydown", (evento) => {
      if (evento.key === "Home" || evento.key === "Enter") {
        evento.preventDefault();
        evento.stopPropagation();
        return restaurarColuna(lado);
      }
      if (evento.key !== "ArrowLeft" && evento.key !== "ArrowRight") return;
      if (novaApp.getBoundingClientRect().width <= 900) return;
      evento.preventDefault();
      evento.stopPropagation();
      const passo = evento.shiftKey ? 48 : 16;
      const sinal = (lado === "side") === (evento.key === "ArrowRight") ? 1 : -1;
      const limites = limitesDaColuna(lado);
      const atual = $(cfg.seletor).getBoundingClientRect().width;
      const nova = Math.min(limites.max, Math.max(limites.min, atual + sinal * passo));
      aplicarLarguraColuna(lado, nova, true);
      anunciar(`Largura do ${cfg.rotulo} ajustada para ${Math.round(nova)} pixels.`);
    });
  });

  if (typeof ResizeObserver === "function") {
    new ResizeObserver(() => ajustarColunasAoEspaco()).observe(novaApp);
  }
}

iniciarDivisoresNova();

// ---------- início ----------

function desenharTudo() {
  desenharModo();
  desenharEtapas();
  desenharRanking();
}

abrirMenu(!telaEstreita.matches && lembrado("vitra-menu") !== "fechado", false);

(async () => {
  try {
    estado.info = await buscarJson("/api/info");
  } catch {
    mostrarTela("nova");
    mostrarErro("Não consegui falar com o servidor. Abra a tela pelo arquivo iniciar.bat.");
    return;
  }
  desenharSistema();
  desenharTudo();
  mostrarTela(telaDoEndereco());
})();
