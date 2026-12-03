"use strict";

// Página «Preguntar»: streaming SSE de /api/ask, Markdown, citas [n] y panel de evidencia.
// conversations.js (cargado antes) añade el hilo y las conversaciones guardadas.

const form = document.getElementById("ask-form");
const question = document.getElementById("question");
const questionClear = document.getElementById("question-clear");
const button = document.getElementById("ask-button");
const askLabel = document.getElementById("ask-label");
const layout = document.getElementById("layout");
const result = document.getElementById("result");
const answerCard = document.getElementById("answer-card");
const answer = document.getElementById("answer");
const copyButton = document.getElementById("copy-answer");
const warning = document.getElementById("warning");
const sourcesTitle = document.getElementById("sources-title");
const sourcesHint = document.getElementById("sources-hint");
const sources = document.getElementById("sources");
const errorBox = document.getElementById("error");
const pin = document.getElementById("pin"); // no existe con el índice vacío
const pinControl = document.getElementById("pin-control");
const pinClear = document.getElementById("pin-clear");
const queryLine = document.getElementById("query-line");
const queryText = document.getElementById("query-text");
const currentQuestionLine = document.getElementById("current-question");
const suggestions = document.getElementById("suggestions");
const evidence = document.getElementById("evidence");
const evidenceBody = document.getElementById("evidence-body");
const evidenceMeta = document.getElementById("evidence-meta");
const evidenceContext = document.getElementById("evidence-context");
const evidenceText = document.getElementById("evidence-text");
const evidenceOpen = document.getElementById("evidence-open");
const evidenceClose = document.getElementById("evidence-close");

// Conversación (spec 160): solo si el servidor tiene conversation_enabled.
const conversationOn = form.dataset.conversation === "1";
const MAX_HISTORY = 20; // AskRequest.history admite como mucho 20 turnos
let history = []; // turnos completados: { question, answer }
let lastDone = null; // evento done de la pregunta en curso
let conversationId = null; // conversación guardada abierta (spec 161)

// Fuentes de la última respuesta (número → fuente) y la pregunta que la produjo.
let currentSources = new Map();
let currentQuestion = "";
let streamText = "";
let renderQueued = false;

// Palabras de 4 letras o más que no merece la pena resaltar.
const STOPWORDS = new Set([
  "como", "cual", "cuales", "cuando", "cuanto", "cuanta", "cuantos", "cuantas", "donde",
  "esta", "este", "esto", "estas", "estos", "para", "pero", "porque", "sobre", "entre",
  "desde", "hasta", "tiene", "tienen", "hace", "puede", "pueden", "debe", "deben",
  "segun", "cada", "algo", "otra", "otro", "otras", "otros", "todo", "toda", "todos",
  "todas", "dice", "decir", "sera", "sean", "habia", "ser", "estan", "documento",
  "documentos",
]);

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function normalize(word) {
  return word.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

// Términos de la pregunta que se resaltan: palabras de 4+ letras que no son vacías
// y cualquier token con dígitos de 2+ caracteres ("17" en "E-17", "2025").
function queryTerms(text) {
  const terms = new Set();
  for (const raw of text.split(/[^\p{L}\p{N}]+/u)) {
    const word = normalize(raw);
    if (/\d/.test(word) ? word.length >= 2 : word.length >= 4 && !STOPWORDS.has(word)) {
      terms.add(word);
    }
  }
  return terms;
}

// HTML del fragmento con <mark> en las palabras que aparecen en la pregunta.
function highlight(text, query) {
  const terms = queryTerms(query);
  return text
    .split(/([\p{L}\p{N}]+)/u)
    .map((part) => (terms.has(normalize(part)) ? `<mark>${escapeHtml(part)}</mark>` : escapeHtml(part)))
    .join("");
}

const CITE_RE = /\[\s*(\d+(?:\s*[,;]\s*\d+)*)\s*\]/g;

// Sustituye [n] (o [n, m]) en el texto ya renderizado, fuera de código y enlaces.
// Sin lista (streaming) son píldoras provisionales; con lista, enlaces a /files/…#page=N.
function linkCitations(root, list) {
  const byNumber = list ? new Map(list.map((s) => [s.number, s])) : null;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) =>
      node.parentElement.closest("code, pre, a") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT,
  });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  for (const node of nodes) {
    const text = node.nodeValue;
    const matches = [...text.matchAll(CITE_RE)];
    if (matches.length === 0) continue;
    const frag = document.createDocumentFragment();
    let last = 0;
    for (const m of matches) {
      const nums = m[1].split(/\s*[,;]\s*/).map(Number);
      if (byNumber && !nums.some((n) => byNumber.has(n))) continue; // sin fuente: texto tal cual
      frag.append(text.slice(last, m.index));
      for (const n of nums) frag.append(citeNode(n, byNumber));
      last = m.index + m[0].length;
    }
    frag.append(text.slice(last));
    node.replaceWith(frag);
  }
}

function showEvidence(n) {
  const s = currentSources.get(n);
  if (!s) return;
  evidenceMeta.replaceChildren(chip("cite-num", String(s.number)), chip("doc-name", s.source, s.source));
  evidenceMeta.append(chip("page", `p. ${s.page}`));
  if (s.heading) evidenceMeta.append(chip("heading", s.heading, s.heading));
  if (typeof s.rerank_score === "number") {
    const tier = s.rerank_score >= 0.7 ? "high" : s.rerank_score >= 0.4 ? "mid" : "low";
    evidenceMeta.append(chip(`score score-${tier}`, `relevancia ${s.rerank_score.toFixed(2)}`));
  }
  evidenceContext.textContent = s.context ? `Contexto: ${s.context}` : "";
  evidenceContext.hidden = !s.context;
  evidenceText.innerHTML = highlight(s.text || "", currentQuestion);
  evidenceOpen.href = s.url;
  evidenceOpen.replaceChildren(icon("file"), el("span", "", `Abrir ${s.source} en la página ${s.page}`), icon("external"));
  for (const a of result.querySelectorAll("a[data-n]")) {
    a.classList.toggle("active", Number(a.dataset.n) === n);
  }
  evidence.hidden = false;
  layout.classList.add("with-evidence");
  document.body.classList.add("evidence-open");
  syncSidebar();
  const mark = evidenceText.querySelector("mark");
  evidenceBody.scrollTop = mark ? Math.max(0, mark.offsetTop - 64) : 0;
  evidence.focus({ preventScroll: window.innerWidth > 960 });
  if (window.innerWidth <= 960) evidence.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function hideEvidence() {
  evidence.hidden = true;
  layout.classList.remove("with-evidence");
  document.body.classList.remove("evidence-open");
  for (const a of result.querySelectorAll("a.active")) a.classList.remove("active");
  syncSidebar();
}

function showDone(data) {
  lastDone = data;
  currentSources = new Map(data.sources.map((s) => [s.number, s]));
  answerCard.hidden = false;
  if (data.no_answer) {
    answerCard.classList.add("no-answer");
    answer.replaceChildren(icon("search"), el("p", "", streamText.trim() || data.text));
  } else {
    renderAnswer(data.text, data.sources, false);
    copyButton.hidden = false;
  }
  sources.replaceChildren(...data.sources.map(sourceItem));
  sourcesTitle.hidden = data.sources.length === 0;
  sourcesHint.hidden = data.sources.length === 0;
  const lines = [...(data.notes || [])];
  if (data.invalid_citations.length > 0) {
    const nums = data.invalid_citations.map((n) => `[${n}]`).join(", ");
    lines.push(`Citas sin fuente descartadas: ${nums}`);
  }
  warning.replaceChildren(icon("alert"), el("span", "", lines.join("\n")));
  warning.hidden = lines.length === 0;
}

function showError(message) {
  errorBox.replaceChildren(icon("error"), el("span", "", `Error: ${message}`));
  errorBox.hidden = false;
  flushRender();
  if (!lastDone && streamText === "") answerCard.hidden = true; // sin caja hueca encima
}

function handleEvent(event, data) {
  if (event === "query") {
    queryText.textContent = `Buscado como: ${data.text}`;
    queryLine.hidden = false;
  } else if (event === "token") {
    streamText += data.text;
    scheduleRender();
  } else if (event === "done") showDone(data);
  else if (event === "error") showError(data.message);
}

async function ask(text) {
  const response = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question: text,
      pinned: pin && pin.value ? [pin.value] : [],
      history: conversationOn ? history.slice(-MAX_HISTORY) : [],
      conversation_id: conversationOn ? conversationId : null,
    }),
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finished = false;
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replaceAll("\r\n", "\n");
    let index = buffer.indexOf("\n\n");
    while (index !== -1) {
      const parsed = parseBlock(buffer.slice(0, index));
      buffer = buffer.slice(index + 2);
      if (parsed) handleEvent(parsed[0], parsed[1]);
      if (parsed && (parsed[0] === "done" || parsed[0] === "error")) finished = true;
      index = buffer.indexOf("\n\n");
    }
  }
  if (!finished) showError("la conexión se cerró sin respuesta");
}

function startTurn(text) {
  currentQuestion = text;
  currentSources = new Map();
  lastDone = null;
  streamText = "";
  hideEvidence();
  if (suggestions) suggestions.hidden = true;
  if (conversationOn) renderThread(); // los turnos anteriores, encima de la respuesta nueva
  currentQuestionLine.textContent = text;
  currentQuestionLine.hidden = false;
  queryLine.hidden = true;
  answerCard.hidden = false;
  answerCard.classList.remove("no-answer");
  answer.innerHTML = SKELETON;
  copyButton.hidden = true;
  sources.innerHTML = "";
  sourcesTitle.hidden = true;
  sourcesHint.hidden = true;
  warning.hidden = true;
  errorBox.hidden = true;
  result.hidden = false;
  syncThreadLayout();
  if (conversationOn) currentQuestionLine.scrollIntoView({ behavior: "smooth", block: "start" });
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = question.value.trim();
  if (!text || button.disabled) return;
  startTurn(text);
  setBusy(true);
  try {
    await ask(text);
    if (conversationOn && lastDone && !lastDone.no_answer) finishTurn(text);
  } catch (err) {
    showError(err.message);
  } finally {
    setBusy(false);
  }
});

// Clic normal en una cita o una fuente: panel de evidencia. Con Ctrl/Cmd/Mayús/Alt o
// el botón central, el enlace abre el documento como siempre.
result.addEventListener("click", (e) => {
  const link = e.target.closest("a[data-n]");
  if (!link || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  const n = Number(link.dataset.n);
  if (!currentSources.has(n)) return;
  e.preventDefault();
  showEvidence(n);
});

evidenceClose.addEventListener("click", hideEvidence);

document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  if (!evidence.hidden) hideEvidence();
  else closeDrawer(true);
});

initComposer();
initConversations();
