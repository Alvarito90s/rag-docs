"use strict";

// Piezas de la respuesta que app.js crea: esqueleto, citas [n], chips y tarjetas de fuente.

const SKELETON = '<div class="skeleton" aria-label="Leyendo los documentos…"><span></span><span></span><span></span></div>';

function citeNode(n, byNumber) {
  const s = byNumber && byNumber.get(n);
  if (!s) return el("span", byNumber ? "cite cite-invalid" : "cite cite-pending", `[${n}]`);
  const a = el("a", "cite", `[${n}]`);
  a.dataset.n = String(n);
  a.href = s.url;
  a.target = "_blank";
  a.rel = "noopener";
  a.title = `${s.source}, p. ${s.page}`;
  return a;
}

function chip(cls, text, title) {
  const span = el("span", `chip-meta ${cls}`, text);
  if (title) span.title = title;
  return span;
}

function sourceItem(s) {
  const li = document.createElement("li");
  li.value = s.number;
  const a = el("a", "source-card");
  a.href = s.url;
  a.target = "_blank";
  a.rel = "noopener";
  a.dataset.n = String(s.number);
  a.title = `${s.source}, p. ${s.page}`;
  a.append(el("span", "cite-num", String(s.number)), fileBadge(s.source));
  a.append(el("span", "source-name", s.source), el("span", "page-badge", `p. ${s.page}`));
  li.appendChild(a);
  return li;
}

function renderAnswer(text, list, streaming) {
  answer.innerHTML = renderMarkdown(text, streaming);
  linkCitations(answer, list);
}

// Pinta ya lo acumulado si hay un render pendiente (error o corte antes de done): con la
// pestaña en segundo plano requestAnimationFrame no llega a ejecutarse.
function flushRender() {
  if (!lastDone && streamText !== "") renderAnswer(streamText, null, false);
}

function scheduleRender() {
  if (renderQueued) return;
  renderQueued = true;
  requestAnimationFrame(() => {
    renderQueued = false;
    if (!lastDone) renderAnswer(streamText, null, true);
  });
}

function parseBlock(block) {
  let event = "message";
  let data = "";
  for (const line of block.split("\n")) {
    if (line.startsWith("event: ")) event = line.slice(7);
    else if (line.startsWith("data: ")) data += line.slice(6);
  }
  return data ? [event, JSON.parse(data)] : null;
}
