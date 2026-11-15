// Vitra — tela de classificação. JavaScript puro, sem biblioteca e sem build.
// Regra de segurança: todo texto que vem do CSV entra com textContent, nunca como HTML.
// Assim um CSV feito de má-fé não consegue executar código nesta página.

const $ = (seletor) => document.querySelector(seletor);

const estado = {
  info: null, // o que /api/info devolve: modelo, versão do prompt, limites e listas de colunas
  arquivo: null, // o CSV escolhido (File ou Blob)
  nomeArquivo: "",
  linhas: 0,
  ranking: null, // a resposta final de /classificar
  modoDoRanking: null, // "llm" ou "regras": o modo que gerou o ranking na tela
  filtro: "todos",
  selId: null, // lead_id do lead aberto no painel de detalhe
  ocupado: false,
  feitos: 0,
  doCache: 0,
  ultimoEvento: 0,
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

function anunciar(texto) {
  $("#status").textContent = texto; // lido por leitores de tela
}

function mostrarErro(texto) {
  const caixa = $("#aviso-erro");
  caixa.replaceChildren(el("b", { text: "ATENÇÃO" }), " ", texto); // o espaço separa o rótulo do texto para leitores de tela
  caixa.hidden = false;
}

// ---------- etapa 1: arquivo ----------

async function carregarArquivo(arquivo, nome) {
  const texto = (await arquivo.text()).replace(/^﻿/, "");
  const linhas = texto.split(/\r?\n/).filter((linha) => linha.trim());
  const colunas = (linhas[0] || "").split(";");

  estado.arquivo = arquivo;
  estado.nomeArquivo = nome;
  estado.linhas = Math.max(linhas.length - 1, 0);
  estado.ranking = null;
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

// ---------- etapa 2: modo e chave ----------

function desenharModo() {
  const info = estado.info;
  const llm = modoEscolhido() === "llm";
  $("#bloco-chave").hidden = !llm;
  $("#aviso-limites").hidden = !llm;
  $("#nota-modo").textContent = llm
    ? `A LLM (${info.modelo}) aplica o critério do prompt ${info.versao_prompt} e escreve o motivo de cada lead.`
    : "As regras do especialista, em código. Sem chave, sem internet e sem limite.";
  $("#nota-chave").textContent = info.chave_no_env
    ? "Há uma chave no arquivo .env. Este campo é opcional. O servidor não salva a chave."
    : "Cole a sua chave. Ela vale só para este pedido. O servidor não salva a chave.";
  $("#aviso-limites").replaceChildren(
    el("b", { text: "CUIDADO" }),
    " ",
    `A chave gratuita aceita ${numero(info.pedidos_por_dia)} pedidos por dia e ${numero(info.tokens_por_minuto)} tokens por minuto. ` +
      `Cada lead novo gasta um pedido. Um CSV com mais de ${numero(info.pedidos_por_dia)} leads novos não termina em um dia. ` +
      "Leads já classificados vêm do cache. O modo regras não tem limite.",
  );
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
    estado.filtro = "todos";
    estado.selId = evento.ranking[0]?.lead_id ?? null;
    estado.feitos = evento.ranking.length;
    estado.doCache = evento.ranking.filter((lead) => lead.do_cache).length;
    return anunciar(`Ranking pronto, com ${evento.ranking.length} leads.`);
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

  try {
    const resposta = await fetch("/classificar", { method: "POST", body: corpo });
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
  } catch {
    mostrarErro("A conexão com o servidor caiu. Os leads já classificados estão no cache. Classifique de novo.");
  }
  estado.ocupado = false;
  $("#aviso-espera").hidden = true;
  desenharTudo();
}

$("#classificar").addEventListener("click", classificar);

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
  // Um só botão principal por tela: "Classificar" antes do ranking, "Baixar" depois.
  botao.className = estado.ranking ? "btn btn-sec" : "btn btn-pri";
  botao.firstChild.textContent = estado.ocupado ? "Classificando… " : estado.ranking ? "Classificar de novo " : "Classificar ";
  $("#prog-rotulo").textContent = llm ? `prompt ${info.versao_prompt} · temp 0` : "regras em código";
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
    $("#titulo").textContent = "Qualificador de leads";
    $("#sub").textContent = estado.arquivo ? "Arquivo carregado. Escolha o modo e classifique." : "Envie um CSV para começar.";
    return desenharDetalhe();
  }

  const leads = estado.ranking;
  const llm = estado.modoDoRanking === "llm";
  const bons = leads.filter((lead) => lead.bom_lead).length;
  const divergencias = leads.filter(diverge).length;
  $("#titulo").textContent = "Leads classificados";
  $("#sub").textContent = llm
    ? `${numero(leads.length)} leads · prompt ${estado.info.versao_prompt} · ${estado.info.modelo}`
    : `${numero(leads.length)} leads · regras do especialista em código`;

  const cartao = (rotulo, valor, base) =>
    el("div", { class: "m" }, el("div", { class: "k", text: rotulo }), el("div", { class: "v", text: valor }), el("div", { class: "base", text: base }));
  $("#metricas").replaceChildren(
    cartao("Leads", numero(leads.length), estado.nomeArquivo),
    cartao("Bons leads", numero(bons), `${Math.round((100 * bons) / leads.length)}% do arquivo`),
    llm
      ? cartao("Do cache", numero(estado.doCache), `${numero(leads.length - estado.doCache)} pedidos novos à API`)
      : cartao("Pedidos à API", "0", "modo regras, sem custo"),
    llm ? cartao("Divergências", numero(divergencias), "LLM ≠ regras") : cartao("Divergências", "—", "só no modo LLM"),
  );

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
  const secao = (titulo, ...filhos) => el("section", { class: "det-s" }, el("h3", { text: titulo }), ...filhos);

  const partes = [
    el(
      "div",
      { class: "det-h" },
      el("div", { class: "row" }, seloPrioridade(lead), seloVeredito(lead.bom_lead)),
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
          el("span", { text: `prompt ${estado.info.versao_prompt}` }),
          "·",
          el("span", { text: estado.info.modelo }),
          "·",
          el("span", { class: lead.do_cache ? "cache" : "", text: lead.do_cache ? "do cache" : "pedido novo" }),
        ),
      ),
      secao(
        "LLM e regras",
        el(
          "div",
          { class: "cmp" },
          el("div", {}, el("div", { class: "who", text: "LLM" }), seloVeredito(lead.bom_lead)),
          el("div", {}, el("div", { class: "who", text: "Regras" }), seloVeredito(lead.bom_lead_regras), el("div", { class: "rule", text: lead.motivo_regras })),
        ),
        diverge(lead)
          ? el("div", { class: "aviso cuidado" }, el("b", { text: "DIVERGE" }), " Revise este lead. A LLM e as regras deram vereditos diferentes.")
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
  if (evento.key === "Enter" && (evento.ctrlKey || evento.metaKey)) {
    evento.preventDefault();
    return classificar();
  }
  if (!estado.ranking || evento.target.matches("input, textarea, select")) return;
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
  const colunas = ["posicao", "empresa", "categoria", "bairro", "cidade", "nota", "avaliacoes", "bom_lead", "prioridade", "motivo"];
  const celula = (valor) => {
    const texto = valor == null ? "" : String(valor);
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

// ---------- início ----------

function desenharTudo() {
  desenharModo();
  desenharEtapas();
  desenharRanking();
}

fetch("/api/info")
  .then((resposta) => resposta.json())
  .then((info) => {
    estado.info = info;
    desenharTudo();
  })
  .catch(() => mostrarErro("Não consegui falar com o servidor. Abra a tela pelo arquivo iniciar.bat."));
