"use strict";

const $ = id => document.getElementById(id);
const icones = {
  grade: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  chuva: '<path d="M6 14a5 5 0 0 1 0-10 7 7 0 0 1 12 3 4 4 0 0 1 0 8M8 14l-2 5m7-5-2 6m7-3-2 5"/>',
  sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>',
  pulso: '<path d="M2 12h5l3-9 4 18 3-9h5"/>',
  mapa: '<path d="M3 5l6-2 6 3 6-2v15l-6 2-6-3-6 2zm6-2v15m6-12v15"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.5"/>',
  fechar: '<path d="m6 6 12 12M6 18 18 6"/>',
  calendario: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18"/>',
  baixar: '<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
  direita: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  seta: '<path d="m6 9 6 6 6-6"/>',
  acidentes: '<path d="M4 11l2-6h12l2 6m-16 0h16a2 2 0 0 1 2 2v5H2v-5a2 2 0 0 1 2-2zm0 7v2m16-2v2M6 14h2m8 0h2"/>',
  com_vitimas: '<path d="M2 20v-2a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v2m1-7a5 5 0 0 1 5 5v2M16 4a4 4 0 0 1 0 7"/><circle cx="9" cy="7" r="4"/>',
  taxa_vitimas: '<circle cx="7" cy="7" r="3"/><circle cx="17" cy="17" r="3"/><path d="M5 19 19 5"/>',
  mortos: '<path d="M20 13c4-6-2-13-8-7-6-6-12 1-8 7l8 8zm-17-1h5l2-3 3 6 2-3h6"/>',
  feridos: '<rect x="3" y="6" width="18" height="15" rx="3"/><path d="M9 6V3h6v3m-3 4v7m-3.5-3.5h7"/>',
};

function icone(nome) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24" class="icone">${icones[nome]}</svg>`;
}

document.querySelectorAll("[data-icone]").forEach(el => el.outerHTML = icone(el.dataset.icone));
if (!window.VISOES) {
  $("erro").hidden = false;
  throw new Error("Execute src/painel.py para gerar visoes.js");
}
const {ano, periodos, metricas, cartoes} = window.VISOES;
const climas = ["chuva", "sol"];
const maiuscula = s => s.charAt(0).toUpperCase() + s.slice(1);
const numero = (n, casas = 0) => n.toLocaleString("pt-BR", {
  minimumFractionDigits: casas, maximumFractionDigits: casas,
});
const taxa = n => n.toLocaleString("pt-BR", {
  style: "percent", minimumFractionDigits: 2, maximumFractionDigits: 2,
});
const assinado = n => (n > 0 ? "+" : "") + numero(n, 2);
const formatar = (k, n) => metricas[k].unidade === "%" ? taxa(n)
  : numero(n, metricas[k].unidade === "média" ? 4 : 0);

let aba, periodo;
function opcoes(id, pares, valor) {
  $(id).replaceChildren(...pares.map(([v, texto]) => new Option(texto, v)));
  $(id).value = valor;
}

function mostrarGeral() {
  const anterior = periodos[periodo.mes - 2];
  $("cartoes").innerHTML = cartoes.map(k => {
    const delta = periodo.geral[k + "_mom"];
    const unidade = metricas[k].variacao;
    const legenda = delta == null ? "Sem comparação" :
      `<span class="delta ${delta > 0 ? "alta" : delta < 0 ? "baixa" : ""}">
        ${assinado(delta)}${unidade === "%" ? "%" : " p.p."}</span>
        <span>${formatar(k, anterior.geral[k])} em ${anterior.nome.slice(0, 3)}.</span>`;
    return `<article class="bloco cartao">
      <div class="linha"><h2>${metricas[k].rotulo}</h2>${icone(k)}</div>
      <strong>${formatar(k, periodo.geral[k])}</strong><div class="anterior">${legenda}</div>
    </article>`;
  }).join("");
  const topo = periodo.ufs.slice(0, 5);
  $("barras").innerHTML = topo.map(u =>
    `<div class="barra"><b>${u.uf}</b><div><span style="width:${100 * u.com_vitimas_uf / topo[0].com_vitimas_uf}%"></span></div>
      <b>${numero(u.com_vitimas_uf)}</b></div>`).join("");
  $("destaques").innerHTML = climas.map(c =>
    `<div class="tempo ${c}"><span class="selo">${icone(c)}</span><div>${maiuscula(c)}
      <strong>${numero(periodo.clima[c].com_vitimas)} <small>${taxa(periodo.clima[c].taxa_vitimas)}</small></strong>
    </div></div>`).join("");
}

function mostrarComparacao() {
  const gravidade = aba === "gravidade";
  const chaves = gravidade ? ["media_mortos", "media_feridos"] : ["com_vitimas", "taxa_vitimas"];
  const medidas = gravidade ? ["acidentes", "mortos", "feridos", ...chaves] : cartoes;
  opcoes("medida", chaves.map(k => [k, metricas[k].rotulo]), chaves[0]);
  $("titulo-serie").textContent = gravidade ? "Gravidade por mês" : "Acidentes com vítimas por mês";
  $("subtabela").textContent = maiuscula(periodo.nome) + " de " + ano;
  $("pares").innerHTML = climas.map(c => `<article class="bloco par ${c}">
    <div class="tempo"><span class="selo">${icone(c)}</span><div><h2>${maiuscula(c)}</h2>
    <p>${numero(periodo.clima[c].acidentes)} acidentes</p></div></div>
    ${chaves.map(k => `<div><p>${metricas[k].rotulo}</p>
      <strong>${formatar(k, periodo.clima[c][k])}</strong></div>`).join("")}
  </article>`).join("");
  $("tabela-clima").innerHTML = `<thead><tr><th>Indicador</th><th>Chuva</th><th>Sol</th></tr></thead>
    <tbody>${medidas.map(k => `<tr><th>${metricas[k].rotulo}</th>
    ${climas.map(c => `<td>${formatar(k, periodo.clima[c][k])}</td>`).join("")}</tr>`).join("")}</tbody>`;
  $("nota-clima").textContent = gravidade
    ? "As médias incluem acidentes sem vítimas. Os casos com mais de 6 mortos ou mais de 13 feridos ficaram em quarentena. A comparação descreve os registros tratados."
    : "A taxa considera todos os acidentes de cada clima. A PRF registra “céu claro” separadamente de “sol”. As diferenças observadas não demonstram efeito causal.";
}

function mostrarUfs() {
  const rotulos = {chuva_maior: "Taxa maior na chuva", sol_maior: "Taxa maior no sol",
    empates: "Taxas iguais", sem_par: "Sem os dois climas"};
  $("resumo").innerHTML = Object.entries(rotulos).map(([k, texto]) =>
    `<div class="bloco cartao"><h2>${texto}</h2><strong>${periodo.resumo[k]}</strong></div>`).join("");
  tabelaUfs();
}

const colunas = {uf:"UF", regiao:"Região", com_vitimas_uf:"Com vítimas · total",
  n_chuva:"Acidentes · chuva", taxa_chuva:"Taxa · chuva", n_sol:"Acidentes · sol",
  taxa_sol:"Taxa · sol", diferenca_pp:"Diferença (p.p.)"};
let ordem = "com_vitimas_uf", crescente = false;

function estados() {
  return periodo.ufs.filter(u => !$("regiao").value || u.regiao === $("regiao").value).sort((a,b) => {
    const x = a[ordem], y = b[ordem];
    if (x == null || y == null) return (x == null) - (y == null);
    return (crescente ? 1 : -1) * (typeof x === "string" ? x.localeCompare(y) : x - y);
  });
}
function valorUf(k, v) {
  if (v == null) return "—";
  if (k === "diferenca_pp") return assinado(v);
  if (k.startsWith("taxa")) return taxa(v);
  return typeof v === "string" ? v : numero(v);
}
function tabelaUfs() {
  $("tabela-ufs").innerHTML = `<thead><tr>${Object.entries(colunas).map(([k, nome]) =>
    `<th aria-sort="${ordem === k ? crescente ? "ascending" : "descending" : "none"}">
    <button data-chave="${k}">${nome} ${ordem === k ? crescente ? "↑" : "↓" : "↕"}</button></th>`).join("")}
    </tr></thead><tbody>${estados().map(u =>
      `<tr>${Object.keys(colunas).map(k => `<td>${valorUf(k, u[k])}</td>`).join("")}</tr>`).join("")}</tbody>`;
}
$("tabela-ufs").onclick = event => {
  const chave = event.target.dataset.chave;
  if (!chave) return;
  crescente = ordem === chave ? !crescente : ["uf","regiao"].includes(chave);
  ordem = chave;
  tabelaUfs();
  document.querySelector("[data-chave='" + ordem + "']").focus();
};

// As escalas abaixo só posicionam os valores já calculados no catálogo.
function desenharSerie() {
  if (!aba || aba === "ufs") return;
  const geral = aba === "geral";
  const figura = $(geral ? "serie" : "serie-clima");
  const chave = $(geral ? "indicador" : "medida").value;
  const series = (geral ? ["geral"] : climas).map(c =>
    periodos.map(p => geral ? p.geral[chave] : p.clima[c][chave]));
  const valores = series.flat(), largura = figura.clientWidth, altura = figura.clientHeight;
  if (!largura || !altura) return;
  const minimo = Math.min(...valores), maximo = Math.max(...valores);
  const escala = (maximo - minimo || 1) / 4;
  const potencia = 10 ** Math.floor(Math.log10(escala));
  const passo = [1, 2, 2.5, 5, 10].find(n => n * potencia >= escala) * potencia;
  const base = Math.max(0, Math.floor(minimo / passo) * passo);
  const teto = Math.ceil(maximo / passo) * passo || passo;
  const esquerda = 47, direita = largura - 22, topo = 32, fim = altura - 30;
  const x = i => esquerda + i * (direita - esquerda) / 11;
  const y = v => fim - (v - base) * (fim - topo) / (teto - base);
  const coord = (v,i) => x(i) + "," + y(v);
  const selecionado = periodo.mes - 1;
  let svg = `<svg width="${largura}" height="${altura}" aria-label="${metricas[chave].rotulo} por mês">
    <defs><linearGradient id="cor-${aba}" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#3878fa" stop-opacity=".22"/><stop offset="1" stop-color="#3878fa" stop-opacity=".015"/>
    </linearGradient></defs>`;
  for (let i = 0; i <= Math.round((teto - base) / passo); i++) {
    const v = base + passo * i;
    const texto = chave === "taxa_vitimas" ? numero(v * 100, passo < .01 ? 1 : 0) + "%"
      : numero(v, passo >= 1 ? 0 : passo >= .1 ? 1 : 2);
    svg += `<path d="M${esquerda} ${y(v)}H${direita}" class="guia"/>
      <text x="${esquerda - 10}" y="${y(v)+4}" text-anchor="end">${texto}</text>`;
  }
  for (const [j, serie] of series.entries()) {
    const cor = j === 0 ? "var(--azul)" : "var(--sol)";
    const linha = "M" + serie.map(coord).join("L");
    if (geral) svg += `<path d="${linha}V${fim}H${esquerda}Z" fill="url(#cor-${aba})"/>`;
    svg += `<path d="${linha}" fill="none" stroke="${cor}" stroke-width="2.8" stroke-linejoin="round"/>`;
    serie.forEach((v,i) => {
      if (i === selecionado) svg += `<circle cx="${x(i)}" cy="${y(v)}" r="9" fill="${cor}" opacity=".15"/>`;
      svg += `<circle cx="${x(i)}" cy="${y(v)}" r="${i === selecionado ? 5 : 3.5}"
        fill="${i === selecionado ? cor : "white"}" stroke="${cor}" stroke-width="2"/>`;
    });
  }
  if (geral) {
    const v = series[0][selecionado], cy = y(v) - 22;
    const cx = Math.max(esquerda + 30, Math.min(largura - 36, x(selecionado)));
    svg += `<rect x="${cx-32}" y="${cy-10}" width="64" height="21" fill="var(--azul)" rx="5"/>
      <text x="${cx}" y="${cy+4}" class="etiqueta">${formatar(chave,v)}</text>`;
  }
  const passoX = x(1) - x(0);
  periodos.forEach((p,i) => {
    const nome = maiuscula(p.nome.slice(0, largura < 465 ? 1 : 3));
    const rotulo = `${p.nome}, ` + series.map((s,j) =>
      `${geral ? metricas[chave].rotulo : climas[j]} ${formatar(chave,s[i])}`).join(", ");
    svg += `<text class="${i === selecionado ? "ativo" : ""}" x="${x(i)}" y="${altura-6}">${nome}</text>
      <rect class="alvo" data-i="${i}" role="button" tabindex="0" aria-label="${rotulo}"
        x="${x(i) - passoX/2}" y="0" width="${passoX}" height="${altura}"/>`;
  });
  figura.innerHTML = svg + '</svg><div class="dica" hidden></div>';
  const dica = figura.querySelector(".dica");
  for (const alvo of figura.querySelectorAll(".alvo")) {
    const i = Number(alvo.dataset.i);
    alvo.onfocus = alvo.onmouseenter = () => {
      dica.innerHTML = `<b>${maiuscula(periodos[i].nome)}</b>` + series.map((s,j) =>
        `<div>${geral ? metricas[chave].rotulo : maiuscula(climas[j])} · ${formatar(chave,s[i])}</div>`).join("");
      dica.hidden = false;
      dica.style.left = Math.min(largura - dica.offsetWidth, Math.max(0, x(i) - dica.offsetWidth / 2)) + "px";
    };
    alvo.onblur = alvo.onmouseleave = () => dica.hidden = true;
    alvo.onclick = () => {
      $("mes").value = i + 1;
      atualizar();
    };
    alvo.onkeydown = e => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        alvo.onclick();
        figura.querySelectorAll(".alvo")[i].focus();
      }
    };
  }
}

function baixar() {
  const geral = aba === "geral", uf = aba === "ufs";
  const chaves = geral ? cartoes : [...cartoes, "media_mortos", "media_feridos"];
  const linhas = uf
    ? [Object.values(colunas), ...estados().map(u => Object.keys(colunas).map(k => valorUf(k,u[k])))]
    : geral
      ? [["Indicador", "Valor", "Variação mensal", "Unidade"], ...chaves.map(k =>
        [metricas[k].rotulo, formatar(k, periodo.geral[k]), periodo.geral[k + "_mom"] == null
          ? "" : numero(periodo.geral[k + "_mom"], 2), metricas[k].variacao])]
      : [["Clima", ...chaves.map(k => metricas[k].rotulo)], ...climas.map(c =>
        [maiuscula(c), ...chaves.map(k => formatar(k, periodo.clima[c][k]))])];
  const csv = linhas.map(l => l.join(";")).join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob(["\ufeff", csv], {type: "text/csv;charset=utf-8"}));
  link.download = `prf-${aba}-${ano}-${String(periodo.mes).padStart(2,"0")}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function atualizar() {
  periodo = periodos[Number($("mes").value) - 1];
  const hash = location.hash.slice(1);
  aba = Object.hasOwn(periodo.titulos, hash) ? hash : "geral";
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash === "#" + aba) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  $("aba-geral").hidden = aba !== "geral";
  $("comparacao").hidden = !["clima","gravidade"].includes(aba);
  $("aba-ufs").hidden = aba !== "ufs";
  $("titulo").textContent = periodo.titulos[aba];
  const anterior = periodos[periodo.mes - 2];
  const escopo = aba === "ufs" ? "Comparação entre UFs com os dois climas" : "Registros de chuva e sol";
  $("contexto").textContent = aba === "geral"
    ? "Brasil · Todas as condições meteorológicas · " + (anterior ? "Comparação com " + anterior.nome : "Sem mês anterior na base")
    : `Brasil · ${maiuscula(periodo.nome)} de ${ano} · ${escopo}`;
  if (aba === "geral") mostrarGeral();
  else if (aba === "ufs") mostrarUfs();
  else {
    const medida = $("medida").value;
    mostrarComparacao();
    if (Array.from($("medida").options).some(o => o.value === medida)) $("medida").value = medida;
  }
  desenharSerie();
}

opcoes("mes", periodos.map(p => [p.mes, maiuscula(p.nome) + " " + ano]), 12);
opcoes("indicador", cartoes.map(k => [k, metricas[k].rotulo]), "com_vitimas");
const regioes = [...new Set(periodos.flatMap(p => p.ufs.map(u => u.regiao)))].sort();
opcoes("regiao", [["","Todas as regiões"], ...regioes.map(r => [r,r])], "");
$("mes").onchange = atualizar;
$("indicador").onchange = $("medida").onchange = desenharSerie;
$("regiao").onchange = tabelaUfs;
$("sobre").onclick = () => $("metodo").showModal();
$("fechar").onclick = () => $("metodo").close();
$("baixar").onclick = baixar;
window.addEventListener("hashchange", () => { atualizar(); window.scrollTo(0, 0); });
const resize = new ResizeObserver(desenharSerie);
resize.observe($("serie"));
resize.observe($("serie-clima"));
atualizar();
