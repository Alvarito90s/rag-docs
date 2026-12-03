"use strict";

const form = document.getElementById("ask-form");
const question = document.getElementById("question");
const button = document.getElementById("ask-button");
const layout = document.getElementById("layout");
const result = document.getElementById("result");
const answer = document.getElementById("answer");
const warning = document.getElementById("warning");
const sourcesTitle = document.getElementById("sources-title");
const sourcesHint = document.getElementById("sources-hint");
const sources = document.getElementById("sources");
const errorBox = document.getElementById("error");
const pin = document.getElementById("pin"); // no existe con el índice vacío
const queryLine = document.getElementById("query-line");
const currentQuestionLine = document.getElementById("current-question");
const conversation = document.getElementById("conversation");
const thread = document.getElementById("thread");
const newConversation = document.getElementById("new-conversation");
// Conversación (spec 160): solo si el servidor tiene conversation_enabled.
const conversationOn = form.dataset.conversation === "1";
let history = []; // turnos completados: { question, answer }
let lastDone = null; // evento done de la pregunta en curso
// Conversaciones guardadas (spec 161): id de la abierta y lista del servidor.
const saved = document.getElementById("saved");
const savedList = document.getElementById("saved-list");
const MAX_HISTORY = 20; // AskRequest.history admite como mucho 20 turnos
let conversationId = null;
const evidence = document.getElementById("evidence");
const evidenceMeta = document.getElementById("evidence-meta");
const evidenceContext = document.getElementById("evidence-context");
const evidenceText = document.getElementById("evidence-text");
const evidenceOpen = document.getElementById("evidence-open");
const evidenceClose = document.getElementById("evidence-close");

// Fuentes de la última respuesta (número → fuente) y la pregunta que la produjo.
let currentSources = new Map();
let currentQuestion = "";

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
  return word.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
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

function linkCitations(text, list) {
  const byNumber = new Map(list.map((s) => [s.number, s]));
  return escapeHtml(text).replace(/\[(\d+)\]/g, (match, n) => {
    const s = byNumber.get(Number(n));
    if (!s) return match;
    const title = escapeHtml(`${s.source}, p. ${s.page}`);
    return `<a class="cite" data-n="${s.number}" href="${s.url}" target="_blank" title="${title}">${match}</a>`;
  });
}

function showEvidence(n) {
  const s = currentSources.get(n);
  if (!s) return;
  const parts = [`[${s.number}]`, s.source, `p. ${s.page}`];
  if (s.heading) parts.push(s.heading);
  if (typeof s.rerank_score === "number") parts.push(`relevancia ${s.rerank_score.toFixed(2)}`);
  evidenceMeta.textContent = parts.join(" · ");
  evidenceContext.textContent = s.context ? `Contexto: ${s.context}` : "";
  evidenceContext.hidden = !s.context;
  evidenceText.innerHTML = highlight(s.text || "", currentQuestion);
  evidenceOpen.href = s.url;
  evidenceOpen.textContent = `Abrir ${s.source} en la página ${s.page}`;
  for (const a of result.querySelectorAll("a[data-n]")) {
    a.classList.toggle("active", Number(a.dataset.n) === n);
  }
  evidence.hidden = false;
  layout.classList.add("with-evidence");
  evidence.focus({ preventScroll: window.innerWidth > 960 });
  if (window.innerWidth <= 960) evidence.scrollIntoView({ behavior: "smooth", block: "start" });
}

function hideEvidence() {
  evidence.hidden = true;
  layout.classList.remove("with-evidence");
  for (const a of result.querySelectorAll("a.active")) a.classList.remove("active");
}

function renderThread() {
  thread.innerHTML = "";
  for (const turn of history) {
    const li = document.createElement("li");
    const q = document.createElement("p");
    q.className = "turn-q";
    q.textContent = turn.question;
    const a = document.createElement("p");
    a.className = "turn-a";
    // las citas de turnos anteriores ya no enlazan a nada: se quitan del hilo
    a.textContent = turn.answer.replace(/\s*\[\d+(?:\s*[,;]\s*\d+)*\]/g, "");
    li.append(q, a);
    thread.appendChild(li);
  }
}

function setConversationId(id) {
  conversationId = id;
  window.history.replaceState(null, "", id ? `/?c=${encodeURIComponent(id)}` : "/");
  for (const li of savedList.children) li.classList.toggle("current", li.dataset.id === id);
}

function formatWhen(iso) {
  const date = new Date(iso);
  return date.toLocaleString(undefined, { dateStyle: "short", timeStyle: "short" });
}

async function refreshSaved() {
  const response = await fetch("/api/conversations");
  if (!response.ok) return;
  const list = await response.json();
  savedList.innerHTML = "";
  for (const c of list) {
    const li = document.createElement("li");
    li.dataset.id = c.id;
    li.classList.toggle("current", c.id === conversationId);
    const open = document.createElement("button");
    open.type = "button";
    open.className = "saved-open";
    open.textContent = c.title;
    open.title = c.title;
    open.addEventListener("click", () => openConversation(c.id));
    const when = document.createElement("span");
    when.className = "saved-when";
    when.textContent = `${formatWhen(c.updated_at)} · ${c.turns} ${c.turns === 1 ? "turno" : "turnos"}`;
    const del = document.createElement("button");
    del.type = "button";
    del.className = "secondary";
    del.textContent = "Borrar";
    del.setAttribute("aria-label", `Borrar «${c.title}»`);
    del.addEventListener("click", () => deleteConversation(c.id, c.title));
    li.append(open, when, del);
    savedList.appendChild(li);
  }
  saved.hidden = list.length === 0;
}

async function openConversation(id) {
  errorBox.hidden = true;
  const response = await fetch(`/api/conversations/${encodeURIComponent(id)}`);
  if (!response.ok) {
    showError(response.status === 404 ? "la conversación ya no existe" : `HTTP ${response.status}`);
    setConversationId(null);
    return;
  }
  const data = await response.json();
  history = data.turns.map((t) => ({ question: t.question, answer: t.answer }));
  renderThread();
  conversation.hidden = history.length === 0;
  result.hidden = true;
  hideEvidence();
  setConversationId(id);
  question.value = "";
  question.focus();
}

async function deleteConversation(id, title) {
  if (!window.confirm(`¿Borrar la conversación «${title}»?`)) return;
  const response = await fetch(`/api/conversations/${encodeURIComponent(id)}`, { method: "DELETE" });
  if (!response.ok && response.status !== 404) {
    showError(`HTTP ${response.status}`);
    return;
  }
  if (id === conversationId) resetConversation();
  await refreshSaved();
}

function resetConversation() {
  history = [];
  setConversationId(null);
  renderThread();
  conversation.hidden = true;
  result.hidden = true;
  queryLine.hidden = true;
  currentQuestionLine.hidden = true;
  hideEvidence();
  question.value = "";
  question.focus();
}

function showDone(data) {
  lastDone = data;
  currentSources = new Map(data.sources.map((s) => [s.number, s]));
  if (!data.no_answer) answer.innerHTML = linkCitations(data.text, data.sources);
  sources.innerHTML = "";
  for (const s of data.sources) {
    const li = document.createElement("li");
    li.value = s.number;
    const a = document.createElement("a");
    a.href = s.url;
    a.target = "_blank";
    a.dataset.n = String(s.number);
    a.textContent = `${s.source}, p. ${s.page}`;
    li.appendChild(a);
    sources.appendChild(li);
  }
  sourcesTitle.hidden = data.sources.length === 0;
  sourcesHint.hidden = data.sources.length === 0;
  const lines = [...(data.notes || [])];
  if (data.invalid_citations.length > 0) {
    const nums = data.invalid_citations.map((n) => `[${n}]`).join(", ");
    lines.push(`Citas sin fuente descartadas: ${nums}`);
  }
  warning.textContent = lines.join("\n");
  warning.hidden = lines.length === 0;
}

function showError(message) {
  errorBox.textContent = `Error: ${message}`;
  errorBox.hidden = false;
}

function handleEvent(event, data) {
  if (event === "query") {
    queryLine.textContent = `Buscado como: ${data.text}`;
    queryLine.hidden = false;
  } else if (event === "token") answer.textContent += data.text;
  else if (event === "done") showDone(data);
  else if (event === "error") showError(data.message);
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

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = question.value.trim();
  if (!text) return;
  currentQuestion = text;
  currentSources = new Map();
  lastDone = null;
  hideEvidence();
  if (conversationOn) {
    renderThread(); // los turnos anteriores, encima de la respuesta nueva
    currentQuestionLine.textContent = text;
    currentQuestionLine.hidden = false;
  }
  queryLine.hidden = true;
  answer.textContent = "";
  sources.innerHTML = "";
  sourcesTitle.hidden = true;
  sourcesHint.hidden = true;
  warning.hidden = true;
  errorBox.hidden = true;
  result.hidden = false;
  button.disabled = true;
  button.textContent = "Pensando…";
  try {
    await ask(text);
    if (conversationOn && lastDone && !lastDone.no_answer) {
      history.push({ question: text, answer: lastDone.text });
      conversation.hidden = false;
      question.value = "";
      if (lastDone.conversation_id) {
        setConversationId(lastDone.conversation_id);
        refreshSaved();
      }
    }
  } catch (err) {
    showError(err.message);
  } finally {
    button.disabled = false;
    button.textContent = "Preguntar";
  }
});

question.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    form.requestSubmit();
  }
});

// Clic normal en una cita o una fuente: panel de evidencia. Con Ctrl/Cmd/Mayús o
// el botón central, el enlace abre el PDF como siempre.
result.addEventListener("click", (e) => {
  const link = e.target.closest("a[data-n]");
  if (!link || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  const n = Number(link.dataset.n);
  if (!currentSources.has(n)) return;
  e.preventDefault();
  showEvidence(n);
});

evidenceClose.addEventListener("click", hideEvidence);
newConversation.addEventListener("click", resetConversation);

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !evidence.hidden) hideEvidence();
});

// Al cargar: lista de conversaciones guardadas y, con /?c=<id>, la conversación abierta.
if (conversationOn) {
  const initial = new URLSearchParams(window.location.search).get("c");
  if (initial) openConversation(initial).then(refreshSaved);
  else refreshSaved();
}
